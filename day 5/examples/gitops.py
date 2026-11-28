import difflib
import json
from copy import deepcopy
from pathlib import Path

from incident import probe_path, readiness_failures, workload

WEB = "/spec/template/spec/containers/0"
PROBE = f"{WEB}/readinessProbe/httpGet/path"


def proposed_change(expected, state, failures):
    current = state["path"]
    if current == expected:
        return "NO_DRIFT", []
    pods = state["pods"]
    if not pods or any(pod["ready"] or pod["uid"] not in failures for pod in pods.values()):
        return "INSUFFICIENT_EVIDENCE", []
    return "PROPOSE_REPAIR", [
        {"op": "test", "path": f"{WEB}/name", "value": "web"},
        {"op": "test", "path": PROBE, "value": current},
        {"op": "replace", "path": PROBE, "value": expected},
    ]


def proposal_diff(source, current):
    live = deepcopy(source)
    live["spec"]["template"]["spec"]["containers"][0]["readinessProbe"]["httpGet"]["path"] = current
    return "".join(difflib.unified_diff(
        json.dumps(live, indent=2).splitlines(keepends=True),
        json.dumps(source, indent=2).splitlines(keepends=True),
        fromfile="observed/canary.json", tofile="desired/canary.json",
    ))


def run(api, collect):
    def no_drift(evidence):
        return (
            {"read_git_manifest", "read_live_canary"} <= evidence.keys()
            and probe_path(evidence["read_git_manifest"]) == evidence["read_live_canary"]["path"]
        )

    evidence = collect("Compare live readiness with the Git manifest and confirm probe failures", {
        "read_git_manifest": lambda: json.loads(Path(__file__).with_name("canary.json").read_text()),
        "read_live_canary": lambda: workload(api),
        "read_probe_events": lambda: readiness_failures(api),
    }, complete=no_drift)
    source = evidence["read_git_manifest"]
    expected = probe_path(source)
    state = evidence["read_live_canary"]
    failures = evidence.get("read_probe_events", set())
    decision, patch = proposed_change(expected, state, failures)
    confirmed = sum(pod["uid"] in failures for pod in state["pods"].values())
    probe_events = str(confirmed) if "read_probe_events" in evidence else "not queried"
    print(f"Decision: {decision}")
    print(f"Evidence: live readiness {state['path']}; Git readiness {expected}; "
          f"current Pods with readiness 404s: {probe_events}")
    if patch:
        print(proposal_diff(source, state["path"]), end="")
        print(f"JSON Patch: {json.dumps(patch, separators=(',', ':'))}")
        print("Review and server-side dry-run the proposal. No changes were applied.")
