#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

for tool in python3 shellcheck helm kubeconform; do
    if ! command -v "$tool" >/dev/null; then
        printf 'Missing required tool: %s\n' "$tool" >&2
        exit 1
    fi
done

python3 -B -m unittest discover -s 'day 1' -v
PYTHONPATH='day 5/examples' python3 -B -m unittest discover -s 'day 5/tests' -v
bash -n scripts/check.sh
bash -n 'day 4/testWeb.sh'
bash -n 'day 5/examples/run.sh'
shellcheck scripts/check.sh 'day 4/testWeb.sh' 'day 5/examples/run.sh'

expect_usage_error() {
    local status=0
    bash 'day 4/testWeb.sh' "$@" >/dev/null 2>&1 || status=$?
    if [[ $status -ne 2 ]]; then
        printf 'Expected the sampler to reject invalid arguments; got status %s.\n' "$status" >&2
        exit 1
    fi
}
expect_usage_error
expect_usage_error '' 20
expect_usage_error kind-aks-training 0
expect_usage_error kind-aks-training 101

schema=(-strict -summary -kubernetes-version 1.35.0)
kubeconform "${schema[@]}" 'day 2' 'day 4' day3/namespace.yaml \
    'day 5/namespace.yaml' 'day 5/model.yaml' 'day 5/examples/'*.yaml 'day 5/examples/canary.json'
helm lint day3/helm
helm template training-web day3/helm --namespace training-aks | kubeconform "${schema[@]}"
helm template training-web day3/helm --namespace training-aks \
    --set autoscaling.enabled=true | kubeconform "${schema[@]}"
