# Day 4: Troubleshoot readiness and Services

In this local lab, two Deployments return distinct responses behind one
Service. You'll break one readiness check, use Pod events and EndpointSlices
to diagnose it, and restore both backends.

## 1. Deploy two backends

Use the KIND cluster and loaded image from [Day 2](../day%202/README.md).
From the repository root:

```bash
context=kind-aks-training
kubectl --context "$context" apply -f "day 4/namespace.yaml"
kubectl --context "$context" apply -f "day 4/webdeploy1.yaml" \
  -f "day 4/webdeploy2.yaml" -f "day 4/webservice.yaml"
kubectl --context "$context" -n training-reliability rollout status deployment/server1 --timeout=120s
kubectl --context "$context" -n training-reliability rollout status deployment/server2 --timeout=120s
kubectl --context "$context" -n training-reliability get endpointslices \
  -l kubernetes.io/service-name=web \
  -o 'custom-columns=PODS:.endpoints[*].targetRef.name,READY:.endpoints[*].conditions.ready'
bash "day 4/testWeb.sh" "$context" 20
```

Both endpoints should report `true`. The script makes HTTP requests from
inside the cluster and counts exact `Server 1` and `Server 2` responses. A
small sample might favor one backend; the EndpointSlice is the check for
eligibility. A port-forward to a Service selects an individual Pod, so it
doesn't demonstrate distribution across backends.

## 2. Break and diagnose readiness

Set Server 2's readiness probe to a path that returns `404`. Server 2 uses
`Recreate` so the previous healthy Pod is removed during this exercise.

```bash
kubectl --context "$context" -n training-reliability patch deployment/server2 --type=json \
  -p '[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/missing"}]'
kubectl --context "$context" -n training-reliability get pods -l server=server2 --watch
```

Once the replacement Pod is `Running` but `0/1` ready, stop the watch with
Ctrl+C. Check the probe failure in the events and confirm the failing backend
is marked not ready:

```bash
kubectl --context "$context" -n training-reliability describe pod -l server=server2
kubectl --context "$context" -n training-reliability get endpointslices \
  -l kubernetes.io/service-name=web \
  -o 'custom-columns=PODS:.endpoints[*].targetRef.name,READY:.endpoints[*].conditions.ready'
bash "day 4/testWeb.sh" "$context" 20
```

Expect `Server 1: 20` and `Server 2: 0`. A new Pod starts out not ready; if
the `404` event hasn't appeared yet, give the probe a few seconds and check
again. Readiness decides whether the Pod receives Service traffic. Liveness
still succeeds at `/livez`, so the failing readiness check doesn't restart
the container.

## 3. Restore and clean up

```bash
kubectl --context "$context" apply -f "day 4/webdeploy2.yaml"
kubectl --context "$context" -n training-reliability rollout status deployment/server2 --timeout=120s
kubectl --context "$context" -n training-reliability get endpointslices \
  -l kubernetes.io/service-name=web \
  -o 'custom-columns=PODS:.endpoints[*].targetRef.name,READY:.endpoints[*].conditions.ready'
```

Both endpoints should be ready again. If a rollout fails for a reason other
than the deliberate probe change, use `describe pod` to check events and
`logs deployment/server2` to check the app, always with the training context
and namespace.

```bash
kubectl --context "$context" delete namespace training-reliability
kind delete cluster --name aks-training
docker image rm aks-training/web:0.1.0
```

Skip the last two commands if you plan to repeat any local lab or keep the
cluster for [Day 5](../day%205/README.md).
