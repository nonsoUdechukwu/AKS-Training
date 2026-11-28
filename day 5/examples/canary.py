import math
import time
from http.client import HTTPConnection, HTTPException

SAMPLES = 12
BASELINE_ERROR_BUDGET = 0.05
CANARY_ERROR_BUDGET = 0.10
P95_BUDGET_MS = 150


def measure(service):
    latencies = []
    errors = 0
    for number in range(1, SAMPLES + 1):
        client = HTTPConnection(service, 8080, timeout=2)
        start = time.monotonic()
        try:
            client.request("GET", f"/?sample={number}")
            with client.getresponse() as response:
                response.read(64)
                if 200 <= response.status < 300:
                    latencies.append((time.monotonic() - start) * 1000)
                else:
                    errors += 1
        except (OSError, HTTPException):
            errors += 1
        finally:
            client.close()
    latencies.sort()
    p95 = latencies[math.ceil(0.95 * len(latencies)) - 1] if latencies else None
    return {"samples": SAMPLES, "errors": errors, "p95": p95}


def judge(stable, canary):
    if stable["errors"] / stable["samples"] > BASELINE_ERROR_BUDGET or stable["p95"] is None:
        return "HOLD"
    if (canary["errors"] / canary["samples"] > CANARY_ERROR_BUDGET
            or canary["p95"] is None or canary["p95"] > stable["p95"] + P95_BUDGET_MS):
        return "ROLL_BACK"
    return "PROMOTE"


def run(collect):
    evidence = collect("Measure stable and canary HTTP error rates and latency", {
        "sample_stable": lambda: measure("stable"),
        "sample_canary": lambda: measure("canary"),
    })
    for tool, data in evidence.items():
        p95 = f"{data['p95']:.1f} ms" if data["p95"] is not None else "unavailable"
        print(f"Evidence: {tool}: {data['errors']}/{data['samples']} errors; successful p95 {p95}")
    print(f"Decision: {judge(evidence['sample_stable'], evidence['sample_canary'])}")
    print("Policy: hold above 5% stable errors; roll back above 10% canary errors "
          "or for canary p95 more than 150 ms slower. No release changed.")
