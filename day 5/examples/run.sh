#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 || -z ${1:-} ]]; then
    printf 'Usage: bash %s CONTEXT {incident|canary|capacity|gitops} [ADDITIONAL_REPLICAS]\n' "$0" >&2
    exit 2
fi

replicas=${3-3}
case "$2" in
    incident|canary|gitops)
        if [[ $# -eq 3 ]]; then
            printf 'Only capacity accepts ADDITIONAL_REPLICAS.\n' >&2
            exit 2
        fi
        ;;
    capacity)
        if ! [[ "$replicas" =~ ^([1-9]|10)$ ]]; then
            printf 'ADDITIONAL_REPLICAS must be an integer from 1 to 10.\n' >&2
            exit 2
        fi
        ;;
    *)
        printf 'Unknown example: %s\n' "$2" >&2
        exit 2
        ;;
esac

directory=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
client=(kubectl --context="$1" --namespace=training-agents)
"${client[@]}" set env --local -f "$directory/job.yaml" \
    "EXAMPLE=$2" "ADDITIONAL_REPLICAS=$replicas" -o yaml |
    "${client[@]}" create -f - -o name
