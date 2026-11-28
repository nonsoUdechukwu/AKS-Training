# Day 5: Local LLM and Kubernetes agents

Deploy [Qwen2.5 0.5B Instruct][model] with [llama.cpp][runtime]. This
four-bit model is about 491 MB and runs on CPU. Then run four Kubernetes
agent demos: investigate an incident, judge a canary, plan replica capacity,
and draft a GitOps repair. The model picks which tool to use. Python checks
the evidence and makes the recommendation. No GPU or hosted inference API
is needed.

## 1. Choose a cluster

Use the KIND cluster from [Day 2](../day%202/README.md), or recreate it if
you deleted it. For KIND, allocate at least 2 CPUs and 4 GiB of RAM to Docker.
Allow a few GB of free disk space for the node image, the runtime, and the
model. The lab works with Linux x86-64 or ARM64 nodes.

```bash
kind get clusters
# Run this only if aks-training isn't listed:
kind create cluster --name aks-training --wait 120s
context=kind-aks-training
```

For AKS, use the disposable cluster from [Day 3](../day3/README.md) before
you delete its resource group. Start a Bash subshell using that lab's
kubeconfig, then set the context in the subshell:

```bash
KUBECONFIG="$AKS_KUBECONFIG" bash
context=aks-training-cloud
```

Run the rest of the lab from the repository root in the terminal with your
chosen `context`. Nodes need outbound HTTPS to pull container images and
download the model from Hugging Face and its artifact CDN. Inference happens
in the cluster after download. AKS infrastructure can incur charges.

## 2. Serve the model

```bash
kubectl --context "$context" get nodes
kubectl --context "$context" apply -f "day 5/namespace.yaml"
kubectl --context "$context" apply -f "day 5/model.yaml"
kubectl --context "$context" -n training-llm rollout status deployment/llm --timeout=15m
```

The server downloads the pinned GGUF file to an `emptyDir` volume. The file
survives container restarts in the same Pod, but gets downloaded again if
Kubernetes replaces the Pod. The startup and readiness probes wait for the
model to load. One inference slot and a small context window keep memory
usage down.

To try inference directly, forward the private Service to your machine:

```bash
kubectl --context "$context" -n training-llm port-forward --address 127.0.0.1 service/llm 8081:8080
```

In another terminal:

```bash
curl --fail --show-error --silent --max-time 60 \
  http://127.0.0.1:8081/v1/chat/completions \
  --header 'Content-Type: application/json' \
  --data '{"model":"training-model","messages":[{"role":"user","content":"Say hello in one short sentence."}],"max_tokens":24}'
```

Look for a reply in `choices[0].message.content`. Stop the port-forward with
Ctrl+C. If port `8081` is busy, choose another local port in both commands.
The model API has no built-in authentication in this lab. Use a disposable
cluster, don't expose it with an Ingress or LoadBalancer, and don't submit
secrets. Other workloads on the same cluster network can reach the Service.

## 3. Set up the agent demos

The agents run in a separate `training-agents` namespace. They reach the
model through Service DNS, so they don't need a port-forward. This setup
creates two small demo workloads and a namespace-scoped, read-only role.

```bash
kubectl --context "$context" apply -f "day 5/examples/setup.yaml"
files=()
for file in "day 5/examples/"*.py "day 5/examples/"*.json; do
  files+=(--from-file="$file")
done
kubectl --context "$context" -n training-agents create configmap showcase-code \
  "${files[@]}" --dry-run=client -o yaml |
  kubectl --context "$context" -n training-agents apply -f -
kubectl --context "$context" apply -f "day 5/examples/workloads.yaml" \
  -f "day 5/examples/canary.json"
kubectl --context "$context" -n training-agents rollout status deployment/stable --timeout=180s
kubectl --context "$context" -n training-agents rollout status deployment/canary --timeout=180s
```

Continue to the [showcase walkthrough](examples/README.md) for all four
examples, fault injection commands, expected outputs, and discussion prompts.

## 4. Troubleshoot and clean up

```bash
kubectl --context "$context" -n training-llm get pods
kubectl --context "$context" -n training-llm logs deployment/llm --tail=50
kubectl --context "$context" -n training-agents get pods,jobs
```

If the model Pod stays `Pending` or reports `ImagePullBackOff`, use
`kubectl describe pod` with the same context and namespace to check node
capacity and registry access. For repeated startup failures, check the
server log for model download or out-of-memory errors. If the Job can't
connect, confirm the model rollout succeeded before recreating the Job.

```bash
kubectl --context "$context" delete namespace training-agents training-llm
```

On KIND, you can then remove the cluster with
`kind delete cluster --name aks-training`. On AKS, exit the lab subshell and
follow [Day 3 cleanup](../day3/README.md#4-delete-the-azure-lab) to delete
the billed infrastructure.

[model]: https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF
[runtime]: https://github.com/ggml-org/llama.cpp/tree/master/tools/server
