# AKS Training

Build a small Python web app once and follow it from a Docker container to a
local Kubernetes cluster and then to Azure Kubernetes Service (AKS). No Azure
account is needed for the local labs.

| Lab | What you'll learn | What success looks like |
| --- | --- | --- |
| [Day 1: Docker and Python](day%201/README.md) | Build and run an image, publish a port, and read logs. | The container returns a greeting and passes two HTTP health checks. |
| [Day 2: Kubernetes on KIND](day%202/README.md) | Work with Pods, ReplicaSets, Deployments, ConfigMaps, and Services. | Two replicas are ready and the Service returns a greeting from the ConfigMap. |
| [Day 3: Helm and AKS](day3/README.md) | Install a Helm release, then optionally build in Azure Container Registry and deploy to AKS. | The same chart works locally and with an image pulled from ACR in Azure. |
| [Day 4: Diagnose a rollout](day%204/README.md) | Observe Service endpoints, break readiness, and recover. | The Service stays available while a failing Pod is excluded, then both endpoints become ready again. |
| [Day 5: Local LLM and Kubernetes agents](day%205/README.md) | Serve a small model on CPU and run four agents for incident triage, canary checks, capacity planning, and GitOps repair. | The Jobs log which tools they used, the evidence they found, and a recommendation without changing the cluster. |

Start with Day 1, keep its image, and keep the KIND cluster from Day 2 for the
local Helm, troubleshooting, and LLM labs. You can also run the LLM lab
on the optional AKS cluster from Day 3.

## Training slides

The PowerPoint decks include presenter notes and links to the lab guides.
The two teaching sessions cover all five repository labs:

- [Course overview](slides/Azure%20Kubernetes%20Training%20-%20Course%20Overview.pptx) — prerequisites and the five-lab learning path.
- [Day 1](slides/Azure%20Kubernetes%20Training%20-%20Day%201.pptx) — Docker, Python, and Kubernetes on KIND (Labs 1–2).
- [Day 2](slides/Azure%20Kubernetes%20Training%20-%20Day%202.pptx) — Helm, optional AKS, the readiness drill, and four Kubernetes agent demos (Labs 3–5).

## What you need

- Git, Bash, and `curl` 7.71 or newer. Run commands from the repository root
  unless told otherwise. Use a Linux or macOS shell, or Bash in WSL 2 on Windows.
- A running [Docker Engine or Docker Desktop](https://docs.docker.com/get-docker/)
  in Linux container mode. On WSL 2, enable Docker Desktop integration for
  the distribution where you run the labs.
- For Kubernetes: [KIND](https://kind.sigs.k8s.io/docs/user/quick-start/) and
  [kubectl](https://kubernetes.io/docs/tasks/tools/). Use a kubectl minor
  version within one minor of the cluster API server. KIND release notes list
  the Kubernetes version included with each release.
- For Day 3: [Helm](https://helm.sh/docs/intro/install/). The optional Azure
  part also needs an Azure subscription, permissions to create resources and
  assign roles, the [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli),
  and [kubelogin](https://learn.microsoft.com/azure/aks/kubelogin-authentication).
  Azure resources can incur charges.
- Python 3.13 or newer is only needed on the host if running the Python tests.

## Check changes

With Python, [ShellCheck](https://www.shellcheck.net/), Helm, and
[kubeconform](https://github.com/yannh/kubeconform) installed, run:

```bash
bash scripts/check.sh
```

This runs the Python HTTP and agent tests, checks Bash syntax and invalid arguments,
lints the chart, and checks raw and rendered Kubernetes resources against the
Kubernetes 1.35 schema. Schema checks download schemas and don't require a
cluster. For runtime verification, follow the checkpoints in each lab.

## Moving from the old labs

- Use `day 1/Dockerfile` instead of `Dockerfile.dockerfile`. The app serves
  HTTP on port `8080`, not `5000`; it no longer needs Flask or pip. The
  manually configured Azure VM cluster is replaced by KIND for local work.
- Day 2's old Redis and NGINX files are replaced by examples using the Day 1
  app. Apply the new examples in their own namespaces, rather than over old
  resources in `default`. Clean up old resources using the matching manifests
  and their original context, or use a fresh training cluster.
- The legacy Guestbook and Azure Vote images and the WordPress/MySQL Single
  Server walkthrough are retired. The new labs cover Service DNS, Helm
  configuration, managed registry access, and optional `autoscaling/v2`.
  For a multi-service Azure example, see
  [AKS Store Demo](https://learn.microsoft.com/azure/aks/learn/quick-kubernetes-deploy-cli).
  For a managed database follow-up, see
  [Azure Database for MySQL Flexible Server](https://learn.microsoft.com/azure/mysql/flexible-server/overview)
  and keep TLS enabled.
- Day 4 uses a private Service by default. `testWeb.sh` now takes a Kubernetes
  context, not an external IP address.
