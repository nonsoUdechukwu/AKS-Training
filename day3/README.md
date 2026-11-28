# Day 3: Helm and AKS

Helm renders Kubernetes resources from templates and tracks them as a release.
You'll install the same chart on KIND and, optionally, on AKS. The chart keeps
the Service private and uses port-forwarding rather than provisioning a public
load balancer.

## 1. Install the chart locally

Use the cluster and image from [Day 2](../day%202/README.md). From the
repository root:

```bash
context=kind-aks-training
kubectl --context "$context" apply -f day3/namespace.yaml
helm lint day3/helm
helm upgrade --install training-web day3/helm \
  --kube-context "$context" --namespace training-aks \
  --set image.pullPolicy=Never --wait --timeout 120s
kubectl --context "$context" -n training-aks port-forward service/training-web 8080:80
```

From another terminal, `curl --fail http://127.0.0.1:8080/` should return
`Welcome to the Helm lab`. Stop the port-forward with Ctrl+C. Try overriding
the greeting with `--set-string 'greeting=Hello from Helm'` on the same
`helm upgrade --install` command and repeat the check.

Services also have a DNS name inside the cluster. Run a request from a Pod in
the same namespace, where the short name `training-web` resolves to the
Service:

```bash
kubectl --context "$context" -n training-aks exec deployment/training-web -- \
  python -c 'from urllib.request import urlopen; print(urlopen("http://training-web/", timeout=3).read().decode().strip())'
```

When finished with the local release, run:

```bash
helm uninstall training-web --kube-context "$context" --namespace training-aks
kubectl --context "$context" delete namespace training-aks
```

No Azure subscription? Skip to [Day 4](../day%204/README.md).

## 2. Optional: Create an AKS cluster and registry

Use a training subscription or sandbox, with permission to create resource
groups, provision AKS and ACR, run ACR builds, and assign Azure roles.
AKS nodes, disks, networking, registry storage, and builds can cost money.
Use a new resource group dedicated to the lab and delete it when finished.

In the following Bash commands, replace the subscription placeholder and
confirm Azure shows the intended subscription before creating anything.

```bash
az login
SUBSCRIPTION_ID="replace-with-your-subscription-id"
az account show --subscription "$SUBSCRIPTION_ID" --query '{name:name, id:id}' --output table
```

Keep the variables in this terminal. Pick a different region or an available
supported system-node VM size if the sample isn't available.

```bash
LOCATION=eastus
SUFFIX=$(date +%s)
RG="aks-training-$SUFFIX"
ACR="akstraining$SUFFIX"
AKS=aks-training
context=aks-training-cloud

az group create --subscription "$SUBSCRIPTION_ID" --name "$RG" --location "$LOCATION"
az acr create --subscription "$SUBSCRIPTION_ID" --resource-group "$RG" --name "$ACR" \
  --sku Basic --role-assignment-mode rbac
az acr build --subscription "$SUBSCRIPTION_ID" --registry "$ACR" --image training/web:0.1.0 \
  --platform linux/amd64 "day 1"
ACR_SERVER=$(az acr show --subscription "$SUBSCRIPTION_ID" --resource-group "$RG" --name "$ACR" \
  --query loginServer --output tsv)

az aks create --subscription "$SUBSCRIPTION_ID" --resource-group "$RG" --name "$AKS" \
  --node-count 1 --node-vm-size Standard_D4s_v5 --tier free \
  --enable-managed-identity --enable-aad --enable-azure-rbac \
  --disable-local-accounts --no-ssh-key --attach-acr "$ACR"
```

Stop if a provisioning step fails. ACR names are globally unique; change the
suffix if needed. If Azure reports quota or SKU availability issues, check
[system-node pool requirements](https://learn.microsoft.com/azure/aks/use-system-pools)
before choosing a different region or an x86-64 SKU. One node is suitable for
this lab, not for production availability. The free tier does not make the
node or registry free.

The build is performed remotely for the sample x86-64 node. `--attach-acr`
grants the kubelet identity pull access without a registry password. It
requires role-assignment permissions and a registry in RBAC mode; see
[ACR integration](https://learn.microsoft.com/azure/aks/cluster-container-registry-integration)
if using a separately managed registry or one with ABAC enabled.

## 3. Deploy to AKS

Grant your signed-in Microsoft Entra user the cluster role needed to manage
namespaces and Helm releases **on this disposable cluster only**. In a shared
cluster, use roles and namespaces assigned by its administrator. Store the
lab credentials in a separate kubeconfig so these commands don't switch or
overwrite your usual context.

```bash
AKS_ID=$(az aks show --subscription "$SUBSCRIPTION_ID" --resource-group "$RG" --name "$AKS" \
  --query id --output tsv)
USER_ID=$(az ad signed-in-user show --subscription "$SUBSCRIPTION_ID" --query id --output tsv)
az role assignment create --subscription "$SUBSCRIPTION_ID" \
  --role "Azure Kubernetes Service RBAC Cluster Admin" \
  --assignee-object-id "$USER_ID" --assignee-principal-type User --scope "$AKS_ID"

KUBE_DIR=$(mktemp -d)
AKS_KUBECONFIG="$KUBE_DIR/config"
az aks get-credentials --subscription "$SUBSCRIPTION_ID" --resource-group "$RG" --name "$AKS" \
  --file "$AKS_KUBECONFIG" --context "$context" --format exec
kubelogin convert-kubeconfig --kubeconfig "$AKS_KUBECONFIG" -l azurecli
kubectl --kubeconfig "$AKS_KUBECONFIG" --context "$context" get nodes
```

If the role assignment just succeeded but Kubernetes returns `Forbidden`,
allow a few minutes for Azure RBAC to propagate, then retry. Once nodes are
ready:

```bash
kubectl --kubeconfig "$AKS_KUBECONFIG" --context "$context" apply -f day3/namespace.yaml
helm upgrade --install training-web day3/helm \
  --kubeconfig "$AKS_KUBECONFIG" --kube-context "$context" --namespace training-aks \
  --set-string "image.repository=$ACR_SERVER/training/web" --wait --timeout 5m
kubectl --kubeconfig "$AKS_KUBECONFIG" --context "$context" -n training-aks \
  port-forward service/training-web 8080:80
```

From another terminal, `curl --fail http://127.0.0.1:8080/` should return the
same greeting as on KIND. For `ImagePullBackOff`, inspect Pod events with
`kubectl describe pod` using the cloud kubeconfig and `training-aks` namespace.
Check the ACR hostname and tag, kubelet pull permission, and node architecture
before retrying. Don't enable the registry admin user as a workaround.

The chart can also create a CPU-based HorizontalPodAutoscaler. Use
`kubectl top pods` in the target namespace to verify the Metrics API works
before rerunning the matching Helm command with
`--set autoscaling.enabled=true`. Use all existing image overrides when
upgrading. The `autoscaling/v2` resource targets average CPU usage at 70%
of the CPU requested per Pod. KIND doesn't provide a Metrics API out of the
box, and idle traffic may not cause any scaling.

## 4. Delete the Azure lab

To use this AKS cluster for [Day 5](../day%205/README.md), run that lab before
deleting the resource group.

Stop the port-forward with Ctrl+C. Check that the selected group contains
only the lab resources, then confirm the deletion when Azure prompts.

```bash
az resource list --subscription "$SUBSCRIPTION_ID" --resource-group "$RG" --output table
az group delete --subscription "$SUBSCRIPTION_ID" --name "$RG"
az group exists --subscription "$SUBSCRIPTION_ID" --name "$RG"
rm -- "$AKS_KUBECONFIG"
rmdir -- "$KUBE_DIR"
```

`az group exists` should print `false`. Deleting the Helm release alone
would leave the billed Azure infrastructure behind. Continue with
[Day 4 on KIND](../day%204/README.md).
