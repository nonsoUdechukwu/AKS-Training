#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 || -z ${1:-} ]]; then
    printf 'Usage: bash %s CONTEXT [REQUESTS]\n' "$0" >&2
    exit 2
fi

requests=${2-20}
if ! [[ "$requests" =~ ^([1-9][0-9]?|100)$ ]]; then
    printf 'REQUESTS must be an integer from 1 to 100.\n' >&2
    exit 2
fi

if ! command -v kubectl >/dev/null; then
    printf 'kubectl is required.\n' >&2
    exit 1
fi

# Use an in-cluster client so requests reach the Service, not a port-forwarded Pod.
kubectl --context="$1" --namespace=training-reliability \
    exec -i deployment/server1 -c web -- python - "$requests" <<'PY'
import sys
from urllib.request import ProxyHandler, build_opener

opener = build_opener(ProxyHandler({}))
counts = {b"Server 1\n": 0, b"Server 2\n": 0}
for request in range(1, int(sys.argv[1]) + 1):
    try:
        with opener.open("http://web/", timeout=3) as response:
            body = response.read(64)
            if response.status != 200 or body not in counts:
                sys.exit(f"Request {request}: unexpected HTTP {response.status} body {body!r}")
    except OSError as error:
        sys.exit(f"Request {request} failed: {error}")
    counts[body] += 1

for backend, count in counts.items():
    print(f"{backend.decode().strip()}: {count}")
PY