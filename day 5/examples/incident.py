from collections import Counter

APPS = "apis/apps/v1"
DISCOVERY = "apis/discovery.k8s.io/v1"
IMAGE_ERRORS = {"ErrImagePull", "ImagePullBackOff", "ErrImageNeverPull", "InvalidImageName"}


def deployment(api):
    return api.get("deployments/canary", APPS)


def container(deploy):
    containers = deploy["spec"]["template"]["spec"]["containers"]
    if len(containers) != 1 or containers[0]["name"] != "web":
        raise ValueError("expected exactly one web container in the lab Deployment")
    return containers[0]


def probe_path(deploy):
    return container(deploy)["readinessProbe"]["httpGet"]["path"]


def workload(api):
    deploy = deployment(api)
    service = api.get("services/canary")
    pods = {}
    for pod in api.get("pods", labelSelector="app=canary")["items"] or []:
        metadata = pod["metadata"]
        if metadata.get("deletionTimestamp"):
            continue
        statuses = pod.get("status", {}).get("containerStatuses", [])
        web = next((status for status in statuses if status["name"] == "web"), {})
        pods[metadata["name"]] = {
            "uid": metadata["uid"],
            "ready": web.get("ready", False),
            "waiting": web.get("state", {}).get("waiting", {}).get("reason"),
        }
    return {
        "labels": deploy["spec"]["template"]["metadata"]["labels"],
        "selector": service["spec"].get("selector", {}),
        "path": probe_path(deploy),
        "image": container(deploy)["image"],
        "pods": pods,
    }


def endpoints(api):
    slices = api.get("endpointslices", DISCOVERY, labelSelector="kubernetes.io/service-name=canary")
    return {
        entry["targetRef"]["name"]: entry.get("conditions", {}).get("ready") is not False
        for item in slices["items"] or []
        for entry in item.get("endpoints") or []
        if entry.get("targetRef", {}).get("kind") == "Pod"
        and not entry.get("conditions", {}).get("terminating")
    }


def readiness_failures(api):
    events = api.get("events", fieldSelector="reason=Unhealthy")["items"]
    return {
        event["involvedObject"]["uid"]
        for event in events or []
        if event.get("involvedObject", {}).get("kind") == "Pod"
        and "Readiness probe failed" in event.get("message", "")
        and "statuscode: 404" in event.get("message", "")
    }


def diagnose(state, targets, failures):
    if any(targets.values()):
        return "CANARY_SERVING"
    selector = state["selector"]
    if selector and any(state["labels"].get(key) != value for key, value in selector.items()):
        return "SELECTOR_MISMATCH"
    pods = state["pods"]
    if not pods or any(pod["ready"] for pod in pods.values()):
        return "INSUFFICIENT_EVIDENCE"
    if all(pod["waiting"] in IMAGE_ERRORS for pod in pods.values()):
        return "IMAGE_PULL_FAILED"
    if all(name in targets and pod["uid"] in failures for name, pod in pods.items()):
        return "READINESS_404"
    return "INSUFFICIENT_EVIDENCE"


def describe(tool, result):
    if tool == "read_workload":
        pods = result["pods"].values()
        return (f"{len(pods)} active canary Pods; {sum(pod['ready'] for pod in pods)} ready; "
                f"{sum(pod['waiting'] in IMAGE_ERRORS for pod in pods)} image pull failures")
    if tool == "read_endpoints":
        return f"{sum(result.values())} ready endpoints out of {len(result)}"
    return f"{len(result)} Pod UIDs with readiness 404 events"


def run(api, collect):
    def proven(evidence):
        if not {"read_workload", "read_endpoints"} <= evidence.keys():
            return False
        return diagnose(
            evidence["read_workload"], evidence["read_endpoints"],
            evidence.get("read_probe_events", set()),
        ) != "INSUFFICIENT_EVIDENCE"

    evidence = collect("Find why the canary Service has no ready endpoints", {
        "read_workload": lambda: workload(api),
        "read_endpoints": lambda: endpoints(api),
        "read_probe_events": lambda: readiness_failures(api),
    }, complete=proven, describe=describe)
    state = evidence["read_workload"]
    targets = evidence["read_endpoints"]
    failures = evidence.get("read_probe_events", set())
    decision = diagnose(state, targets, failures)
    waiting = Counter(pod["waiting"] for pod in state["pods"].values() if pod["waiting"])
    confirmed = sum(pod["uid"] in failures for pod in state["pods"].values())
    probe_events = str(confirmed) if "read_probe_events" in evidence else "not queried"
    print(f"Decision: {decision}")
    print(f"Evidence: Service selector {state['selector']}; template labels {state['labels']}")
    print(f"Evidence: EndpointSlice readiness {targets}; container waiting reasons {dict(waiting)}")
    print(f"Evidence: probe path {state['path']}; current Pods with readiness 404s: {probe_events}")
    advice = {
        "SELECTOR_MISMATCH": "Restore the Service selector to app=canary.",
        "IMAGE_PULL_FAILED": f"Check registry access and the configured image: {state['image']}.",
        "READINESS_404": "Compare the readiness path with the application's known-good route.",
        "CANARY_SERVING": "At least one canary endpoint is ready; investigate user traffic separately.",
        "INSUFFICIENT_EVIDENCE": "Wait for reconciliation, then rerun the investigator.",
    }
    print(f"Suggestion: {advice[decision]}")
