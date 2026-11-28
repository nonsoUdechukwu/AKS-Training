# Four Kubernetes agent demos

Start with [Day 5 setup](../README.md) and keep the same Bash terminal and
cluster context. These examples use real Kubernetes APIs and HTTP traffic
in a disposable namespace. **Only run the fault commands on the dedicated
training cluster and namespace.** Run each scenario separately so the
evidence describes one change at a time.

| Demo | Question to put to the room | What learners can verify |
| --- | --- | --- |
| [Incident investigator](#1-incident-investigator) | What broke if the Service still exists but has no ready endpoints? | Three root causes produce the same initial symptom but different evidence. |
| [Canary release judge](#2-canary-release-judge) | Is this release safe to promote? | Real HTTP failures and latency feed an explicit promotion policy. |
| [Capacity planner](#3-capacity-planner) | Will three or five more replicas fit? | CPU and memory must fit on the same node, and namespace quota still applies. |
| [GitOps repair assistant](#4-gitops-repair-assistant) | Which change would return the live probe to the version in Git? | A guarded patch passes server-side dry-run without modifying the workload. |

```mermaid
flowchart LR
    Instructor["Learner or instructor"] --> Job["One agent Job"]
    Job -->|"Choose a tool"| Model["Qwen2.5 on CPU"]
    Model -->|"Allowed tool name"| Job
    Job -->|"Read-only GET and list"| API["Kubernetes API"]
    Job -->|"Synthetic HTTP requests"| Services["Stable and canary Services"]
    Job -->|"Evidence and recommendation"| Logs["Job logs"]
    Instructor -->|"Review and optionally dry-run"| API
```

For a short live demo, prepare the model and workloads before the session.
Show the broken readiness case and GitOps dry-run back to back, then
contrast the healthy and flaky canary. The capacity example works well as
a prediction exercise: have the audience calculate the fit before running
the Job.

## How to run and explain a Job

Define these helpers in your Bash terminal. `demo` starts a fresh Job and
prints its tool trace, observations, and recommendation. Finished Jobs are
deleted after an hour; you can also delete a specific Job after saving its logs.

```bash
lab() {
  kubectl --context "$context" -n training-agents "$@"
}

demo() {
  job=$(bash "day 5/examples/run.sh" "$context" "$@") || return
  printf 'Job: %s\n' "$job"
  if ! lab wait --for=condition=complete "$job" --timeout=250s; then
    lab describe "$job"
    lab logs "$job"
    return 1
  fi
  lab logs "$job"
}
```

Every Job requests a structured choice from the CPU model whenever two or
more tools remain. A typical trace starts with `Model selected: read_workload`.
The model may choose a different order. The investigator gives it counts
from the previous tool, such as the number of ready endpoints, so it can
choose a useful follow-up. It never supplies shell commands, URLs,
Kubernetes operations, or patch values. The code dispatches to named
functions, validates the choices, and calculates conclusions from
observations. The investigator can stop once it proves a cause; the
GitOps assistant can skip event collection when the path hasn't drifted.

## 1. Incident investigator

The investigator reads the canary Deployment and Pod status, compares the
Service selector with the pod template, inspects EndpointSlices, and checks
probe events. Events are matched by **current Pod UID** so a warning from
an earlier rollout doesn't become evidence about the new Pod.

First run `demo incident` against the healthy baseline. Expect
`Decision: CANARY_SERVING`. Then try each fault below, restoring the baseline
in between. The stable workload is left untouched.

### A. Readiness returns 404

```bash
lab patch deployment/canary --type=json \
  -p '[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/missing"}]'
lab get pods -l app=canary --watch
```

Stop the watch after the replacement Pod is `Running` but `0/1` ready.
Use `lab describe pod -l app=canary` and wait for an event containing
`Readiness probe failed` and `404`. Then:

```bash
demo incident
lab apply -f "day 5/examples/canary.json"
lab rollout status deployment/canary --timeout=180s
```

Expect `READINESS_404`: the Pod runs, but it isn't eligible for traffic.
Liveness still checks `/livez`, so the bad readiness path doesn't restart it.

### B. The Service selects the wrong label

```bash
lab patch service/canary -p '{"spec":{"selector":{"app":"does-not-match"}}}'
lab get endpointslices -l kubernetes.io/service-name=canary \
  -o 'custom-columns=PODS:.endpoints[*].targetRef.name,READY:.endpoints[*].conditions.ready'
demo incident
lab apply -f "day 5/examples/workloads.yaml"
```

Run the agent once the EndpointSlice no longer lists a ready endpoint.
Expect `SELECTOR_MISMATCH`: the Pod is healthy, but no Pod has the label
that the Service now selects.

### C. The image doesn't exist

```bash
lab set image deployment/canary web=python:3.13-no-such-aks-training-tag
lab get pods -l app=canary --watch
```

Stop the watch at `ErrImagePull` or `ImagePullBackOff`, then:

```bash
demo incident
lab apply -f "day 5/examples/canary.json"
lab rollout status deployment/canary --timeout=180s
```

Expect `IMAGE_PULL_FAILED` and the configured image in the suggestion.
If you run any fault too early, the Job may print `INSUFFICIENT_EVIDENCE`.
Try that deliberately: ask the room why a `Pending` Pod with no probe
event can't yet prove a bad probe path.

## 2. Canary release judge

Run `demo canary` with both Deployments healthy. The Job sends 12 HTTP
requests to each Service and computes the nearest-rank p95 from successful
requests. It recommends `PROMOTE` only when both of these checks pass:

| Condition | Recommendation |
| --- | --- |
| Stable has more than 5% failed requests, or no successful latency sample. | `HOLD`: there is no trustworthy baseline. |
| Stable is healthy, but canary has more than 10% failed requests, no successful sample, or p95 more than 150 ms slower. | `ROLL_BACK` |
| Neither condition applies. | `PROMOTE` |

Give the canary a deterministic fault: three sample requests get HTTP 503,
even though the health probes pass.

```bash
lab set env deployment/canary PROFILE=flaky
lab rollout status deployment/canary --timeout=180s
demo canary
```

Expect `sample_canary: 3/12 errors` and `ROLL_BACK`. Now exercise the latency
gate. The `slow` profile adds 350 ms to application requests without
affecting the probes:

```bash
lab set env deployment/canary PROFILE=slow
lab rollout status deployment/canary --timeout=180s
demo canary
lab apply -f "day 5/examples/canary.json"
lab rollout status deployment/canary --timeout=180s
```

Expect zero canary errors but a higher p95 and `ROLL_BACK`. For a live
discussion, compare this with the readiness case: traffic can be accepted by
Kubernetes and still return errors or be too slow. Twelve calls are enough
to demonstrate the logic, not enough to justify a production rollout. No
traffic weights, replicas, or releases are changed by the Job.

To see `HOLD`, set `PROFILE=flaky` on `deployment/stable`, wait for its
rollout, and run `demo canary` again. Restore stable with
`lab set env deployment/stable PROFILE-` and wait for rollout.

## 3. Capacity planner

This agent reads CPU and memory requests from the **live** canary Deployment
and the namespace's live ResourceQuota usage. It then uses a **simulated**
[node headroom snapshot](node-headroom.json). Simulated node data makes
the exercise repeatable on a one-node KIND cluster and avoids granting
cluster-wide reads.

```bash
demo capacity 3
demo capacity 5
```

With the initial quota, expect `FITS_ESTIMATE` for three and `DOES_NOT_FIT`
for five. The canary requests 100m CPU and 64 MiB per replica. Node A has
space for two replicas because of CPU; node B has space for two because
of memory. Even though the combined resources appear sufficient to place
more replicas, a single Pod can't split its CPU and memory across nodes.
The planner sums whole slots per node and checks the independent namespace
quota. Recent Jobs can briefly affect the reported quota until it reconciles.

Make quota the blocker without changing the node snapshot:

```bash
lab patch resourcequota/release-budget -p '{"spec":{"hard":{"requests.cpu":"400m"}}}'
lab get resourcequota release-budget
demo capacity 2
lab apply -f "day 5/examples/setup.yaml"
```

Wait until `lab get resourcequota release-budget` reports `400m` hard CPU
before starting the Job. Expect `DOES_NOT_FIT` with `namespace quota` as
the blocker. Restore the initial quota before moving on.

This is a CPU/memory fit estimate, not a scheduler simulation. It excludes
taints, affinity, storage constraints, pod-count limits, and future changes
to node headroom. As an exercise, an instructor with node access can use
`kubectl --context "$context" describe nodes` to compare each test node's
`Allocatable` CPU and memory with its `Allocated resources` requests.
Record only the differences in the fixture, using synthetic node names,
millicores (`m`), and binary memory units (`Ki`, `Mi`, or `Gi`). Predict the
result before refreshing the ConfigMap and running the Job.

## 4. GitOps repair assistant

This demo compares one live field with [the versioned canary
manifest](canary.json). It requires a confirmed readiness 404 from current
Pods before it proposes changing that field. It won’t propose a patch for
an unrelated image pull error or a healthy manifest.

```bash
demo gitops
lab patch deployment/canary --type=json \
  -p '[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/missing"}]'
lab get pods -l app=canary --watch
```

Expect `NO_DRIFT` on the first run. Stop the watch after the replacement Pod
is `Running` but `0/1` ready. Check `lab describe pod -l app=canary` for a
readiness `404`, then run:

```bash
demo gitops
```

Expect `PROPOSE_REPAIR`, a diff from `/missing` to `/readyz`, and a JSON
Patch with `test` operations for the container name and current path. The
diff is scoped to the readiness field; it isn't a complete drift report.
The tests make the proposed change fail if the expected live field changes
before someone uses it.

Copy the Job's patch as data and have the instructor **only dry-run** it:

```bash
patch=$(lab logs "$job" | sed -n 's/^JSON Patch: //p')
if [[ -n "$patch" ]]; then
  lab patch deployment/canary --type=json --dry-run=server -p "$patch" \
    -o jsonpath='{.spec.template.spec.containers[0].readinessProbe.httpGet.path}{"\n"}'
fi
lab get deployment canary \
  -o jsonpath='{.spec.template.spec.containers[0].readinessProbe.httpGet.path}{"\n"}'
```

The dry-run should print `/readyz`; the live object should still print
`/missing`. Restore from Git instead of applying the agent output:

```bash
lab apply -f "day 5/examples/canary.json"
lab rollout status deployment/canary --timeout=180s
demo gitops
```

The final Job should return `NO_DRIFT`. For a discussion, ask which part of
this proposal is validated by Kubernetes and which part still needs human
judgment.

## Permissions, troubleshooting, and cleanup

- The Job's [Role](setup.yaml) grants `get` on the lab's canary Deployment,
  Service, and quota, plus namespace-local `list` on Pods, events, and
  EndpointSlices. It can't read Secrets, exec into containers, or modify
  workloads. Use `lab auth can-i patch deployments
  --as=system:serviceaccount:training-agents:showcase-agent` from an
  administrator context that can impersonate the ServiceAccount. Expect `no`.
- `lab get jobs,pods` shows whether a Job ran. Use `lab logs "$job"` to
  inspect a tool selection or application error and `lab describe "$job"`
  to inspect quota and scheduling failures. A model/API failure stops the
  Job instead of printing a made-up result.
- To rerun after editing a Python or JSON file, repeat the ConfigMap setup
  from [Day 5](../README.md) and start a new Job. If you edit `release.py`,
  also restart the two fixture Deployments and wait for rollout so their
  running Python processes use the new source.
- Finish with [Day 5 cleanup](../README.md#4-troubleshoot-and-clean-up) to
  delete the showcase namespace and model server.
