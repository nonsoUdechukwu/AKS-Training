# DAY 3 LABS

## LAB 1 - Create an AKS Cluster & Deploy App

### 1. Launch Azure Cloud Shell
Launch an Azure Cloud Shell session by clicking the Cloud Shell button on the top-right menu bar in the Azure Portal (https://portal.azure.com).

![alt text](../img/az-shell.png "Azure Shell")

### 2. Create Resource Group
Create a resource group to deploy your AKS cluster:

```bash
az group create --name aks-training --location westeurope
```

![alt text](../img/az-rg.png "Azure Shell")

### 3. Create AKS Cluster
Use the `az aks create` command to create the AKS cluster. The following example creates a cluster named `aks-demo1` with one node, and enables Azure Monitor.

```bash
az aks create \
  --resource-group aks-training \
  --name aks-demo1 \
  --node-count 1 \
  --enable-addons monitoring \
  --generate-ssh-keys
```

### 4. Connect to the Cluster
Get credentials to configure your local `kubectl`:

```bash
az aks get-credentials --resource-group aks-training --name aks-demo1 --admin
```

### 5. Verify Nodes
Use kubectl to get the number of nodes on the cluster:

```bash
kubectl get nodes
```

### 6. Clone the Application
Clone the training repository if you haven't already:

```bash
git clone https://github.com/nonsoUdechukwu/AKS-Training.git
```

### 7. Deploy the Sample App
Navigate to the sample app directory:

```bash
cd AKS-Training/day3/sampleapp
# View the file if you wish
cat azure-vote.yaml
```

![alt text](../img/app-deploy-code.png "Azure kube App deploy")

**Create the application:**
```bash
kubectl apply -f azure-vote.yaml
```

### 8. Check Progress
Check the progress of the application creation:

```bash
kubectl get pods --watch
```

### 9. Access the Application
To get the public address of the load balancer:

```bash
kubectl get service azure-vote-front --watch
```
![alt text](../img/app-deploy-code2.png "Azure kube App deploy")

**Test:** Note the External IP and open it in a browser.

### 10. Clean up (Optional)
To delete resources created by the manifest:
```bash
kubectl delete -f azure-vote.yaml
```

---

## LAB 2 - Deploy WordPress using Helm

### 1. Create MySQL Server
Create a MySQL server (ensure unique name for server).

```bash
az mysql server create --resource-group aks-training --name mydemoserver-$RANDOM --location westeurope --admin-user myadmin --admin-password "P@ssw0rd1234" --sku-name GP_Gen5_2 --version 8.0 --ssl-enforcement disabled --tags AppProfile:WordPress
```

### 2. Create Database
Create the database:

```bash
az mysql db create --resource-group aks-training --server-name <YOUR_SERVER_NAME> --name wpdatabase
```

### 3. Allow Azure Services
Create a firewall rule to allow all Azure-internal IP addresses to access your Server:

```bash
az mysql server firewall-rule create --resource-group aks-training --server-name <YOUR_SERVER_NAME> --name allowanyazureIPs --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0
```

### 4. Allow Local Access (Optional)
Create a firewall rule to connect from your local IP.

```bash
az mysql server firewall-rule create --resource-group aks-training --server-name <YOUR_SERVER_NAME> --name allowmyIP --start-ip-address <YOUR_IP_ADDRESS> --end-ip-address <YOUR_IP_ADDRESS>
```

### 5. Prepare Helm Chart Values
Create a new directory:
```bash
mkdir myblog
cd myblog
```

Create a `values.yaml` file. This file defines how WordPress connects to the database.

**Copy/Paste the following into `values.yaml`:**
(Update the database host/user/password to match what you created strictly)

```yaml
mariadb:
  enabled: false

externalDatabase:
  host: <YOUR_SERVER_NAME>.mysql.database.azure.com
  user: myadmin@<YOUR_SERVER_NAME>
  password: "P@ssw0rd1234"
  database: wpdatabase
  port: 3306

wordpressUsername: admin
wordpressPassword: "StrongPassword123"
wordpressEmail: admin@example.com
```

### 6. Add Bitnami Repo
Install WordPress using Helm from Bitnami.

```bash
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo update
```

### 7. Install WordPress
Install the chart utilizing your `values.yaml`:

```bash
helm install myblog -f values.yaml bitnami/wordpress
```

### 8. Get External IP
Wait for the LoadBalancer to assign an IP:

```bash
kubectl get services --watch
```
Look for `myblog-wordpress` service external IP.

---
**[< Back to Day 2](../day%202/README.md) | [Home](../README.md)**
