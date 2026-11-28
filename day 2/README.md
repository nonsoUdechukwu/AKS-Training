# Day 2: Kubernetes on KIND

You'll run the Day 1 image on a Kubernetes node, then use controllers to keep
it running and a Service to reach it without tracking Pod addresses.

## 1. Start a local cluster

With Docker running and [Day 1](../day%201/README.md) complete, run:

```bash
kind create cluster --name aks-training --wait 120s
context=kind-aks-training
kubectl --context "$context" get nodes
kubectl --context "$context" wait --for=condition=Ready node --all --timeout=120s
kind load docker-image aks-training/web:0.1.0 --name aks-training
```

KIND runs the node in a Docker container. Its container runtime does not see
images built by the host Docker engine until you load them. These manifests use
`imagePullPolicy: Never`, so a missing image is reported instead of trying an
external registry. If you rebuild the same tag, reload it and recreate the
Pods (or use a new tag and update the manifests).

If the training cluster already exists, confirm it with `kind get clusters`
and reuse it instead of creating it again. In a new terminal, set
`context=kind-aks-training` before running the examples.

## 2. Compare a Pod with a ReplicaSet

```bash
kubectl --context "$context" apply -f "day 2/namespace.yaml"
kubectl --context "$context" apply -f "day 2/pod.yaml" -f "day 2/replicaset.yaml"
kubectl --context "$context" -n training-basics get pods,replicasets
kubectl --context "$context" -n training-basics wait \
  --for=condition=Ready pod -l app=web-replicaset --timeout=120s
```

A Pod is the unit Kubernetes schedules. Delete `web-pod` with
`kubectl --context "$context" -n training-basics delete pod web-pod` and it stays
deleted. Delete either Pod labeled `app=web-replicaset` and the ReplicaSet
creates a replacement. A Deployment normally manages ReplicaSets for you and
coordinates updates. The selectors in this lab keep all three examples
separate.

## 3. Deploy, configure, and connect

```bash
kubectl --context "$context" apply -f "day 2/configmap.yaml" \
  -f "day 2/deployment.yaml" -f "day 2/service.yaml"
kubectl --context "$context" -n training-basics rollout status deployment/web --timeout=120s
kubectl --context "$context" -n training-basics get deployment,pods,services
kubectl --context "$context" -n training-basics port-forward service/web 8080:80
```

From another terminal, run:

```bash
curl --fail --show-error --silent http://127.0.0.1:8080/
```

Expect `Welcome from Kubernetes`. The Deployment reads a non-secret setting
from the ConfigMap; Pods must be restarted to pick up changes to settings
injected as environment variables. The private Service selects Pods labeled
`app=web` and maps port `80` to the Pods' named `http` port (`8080`). Requests
help the scheduler place Pods, limits bound their use, and the namespace
enforces Kubernetes' restricted Pod Security Standard.

If the rollout times out, check `get pods`, `describe pod <pod-name>`, and
`logs deployment/web` using the same context and namespace. For
`ErrImageNeverPull`, check the tag and rerun `kind load docker-image`. For a
Service with no ready backends, compare the Pod labels and readiness to the
Service selector:

```bash
kubectl --context "$context" -n training-basics get pods --show-labels
kubectl --context "$context" -n training-basics get endpointslices \
  -l kubernetes.io/service-name=web
```

## 4. Clean up the lab

Stop the port-forward with Ctrl+C, then delete just this lab's namespace.

```bash
kubectl --context "$context" delete namespace training-basics
```

Keep the cluster for [Day 3](../day3/README.md) or
[Day 4](../day%204/README.md). If you're finished with it, delete only the
named cluster: `kind delete cluster --name aks-training`.
