import json
import re
from pathlib import Path

from incident import container, deployment


def quantity(text, resource):
    match = re.fullmatch(r"([0-9]+)(m|Ki|Mi|Gi)?", text)
    if not match:
        raise ValueError(f"unsupported lab {resource} quantity: {text}")
    amount, suffix = match.groups()
    factors = {None: 1000, "m": 1} if resource == "cpu" else {
        None: 1, "Ki": 2**10, "Mi": 2**20, "Gi": 2**30,
    }
    if suffix not in factors:
        raise ValueError(f"unsupported lab {resource} unit: {suffix}")
    return int(amount) * factors[suffix]


def resources(values, prefix=""):
    return [quantity(values[f"{prefix}{resource}"], resource) for resource in ("cpu", "memory")]


def fits(headroom, pod):
    if any(request <= 0 for request in pod):
        raise ValueError("capacity planning needs positive CPU and memory requests")
    return max(0, min(available // request for available, request in zip(headroom, pod)))


def plan(request, quota_remaining, nodes, replicas):
    quota_fit = fits(quota_remaining, request)
    by_node = {name: fits(headroom, request) for name, headroom in nodes.items()}
    if not by_node:
        raise ValueError("node snapshot is empty")
    node_fit = sum(by_node.values())
    blockers = [name for name, available in (("namespace quota", quota_fit), ("node snapshot", node_fit))
                if replicas > available]
    return quota_fit, by_node, blockers


def quota(api):
    quota_object = api.get("resourcequotas/release-budget")
    status = quota_object.get("status", {})
    if not status.get("used") or status.get("hard") != quota_object["spec"]["hard"]:
        raise ValueError("namespace quota status is not reconciled; wait and retry")
    return [hard - used for hard, used in zip(
        resources(status["hard"], "requests."), resources(status["used"], "requests."),
    )]


def snapshot():
    data = json.loads(Path(__file__).with_name("node-headroom.json").read_text())
    return {name: resources(values) for name, values in data.items()}


def run(api, collect, replicas):
    evidence = collect("Check whether additional canary replicas fit CPU and memory budgets", {
        "read_namespace_quota": lambda: quota(api),
        "read_replica_requests": lambda: resources(container(deployment(api))["resources"]["requests"]),
        "read_node_snapshot": snapshot,
    })
    request = evidence["read_replica_requests"]
    quota_fit, by_node, blockers = plan(
        request, evidence["read_namespace_quota"], evidence["read_node_snapshot"], replicas,
    )
    print(f"Evidence: each replica requests {request[0]}m CPU and {request[1] / 2**20:g} MiB memory")
    print(f"Evidence: live namespace quota fits {quota_fit}; simulated slots per node {by_node}")
    if blockers:
        print(f"Decision: DOES_NOT_FIT ({replicas} additional replicas; blocked by {', '.join(blockers)})")
    else:
        print(f"Decision: FITS_ESTIMATE ({replicas} additional replicas)")
    print("Scope: namespace quota is live; node headroom is a snapshot, not scheduler state.")
