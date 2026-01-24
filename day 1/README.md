# DAY 1 LABS

## Install Docker

Copy and paste the following on your Ubuntu VM:

```bash
sudo apt-get update
sudo apt-get install -y curl
curl -sSL https://get.docker.com/ | sh
sudo usermod -aG docker $(whoami)
# You must log out and log back in for group changes to take effect
```

## Lab 1 - Docker

To perform these labs, kindly connect and login to your Linux VM on Azure (https://portal.azure.com), ssh with putty from your desktop.
Run the command `sudo -i` to switch to root if you haven't added your user to the docker group yet.

1.  What is the version of Docker Server Engine running on the VM?
    
    Run the command:
    ```bash
    docker version
    ```

    ![alt text](../img/docker-version.png "docker version")

2.  Check if any containers are running on the host
     
    Run the command:
    ```bash
    docker ps
    ```

    ![alt text](../img/docker-ps.png "docker ps")

3.  Check the number of images on the host 
   
    Run the command:
    ```bash
    docker images
    ```
    ![alt text](../img/docker-img.png "docker image")

4.  Run a container with the `nginx:latest` image and name it `webapp`
    
    Run the command:
    ```bash
    docker run --name webapp -d nginx:latest
    ``` 

    ![alt text](../img/docker-output.png "docker image")

    *(Note: Added `-d` to run in detached mode, otherwise press `ctrl + c` to terminate if running interactively)*

5.  Check the number of images on the host 
    
    Run the command:
    ```bash
    docker images
    ```

    ![alt text](../img/docker-img2.png "docker image")

6.  Check if any containers are running on the host

    Run the command:
    ```bash
    docker ps
    ```
    
    ![alt text](../img/docker-ps.png "docker ps")

7.  Check all exited containers

    Run the command:
    ```bash
    docker ps -a
    ```

    ![alt text](../img/docker-psa.png "docker ps -a")

8.  Start the webapp container again (if it was stopped)
 
    Run the command:
    ```bash
    docker start webapp
    ```

    ![alt text](../img/docker-start.png "docker start")

9.  Get the Container ID of the webapp container and confirm the port number

    Run the command:
    ```bash
    docker ps -a
    ```

    ![alt text](../img/docker-psa2.png "docker ps -a")

10. Get the IP address of the webapp

    Run the command:
    ```bash
    docker inspect <containerid> | grep "IPAddress"
    ```

    ![alt text](../img/docker-inspect.png "docker get ip address")

11. Use curl to confirm the webapp container is running. (This should display a sample page)

    Run the command:
    ```bash
    curl <container-ip>:80
    # Example: curl 172.17.0.2:80
    ```

    ![alt text](../img/curl-output.png "curl output")

12. Run another container using Apache and terminate with `ctrl + c` (if not using -d)

    Run the command:
    ```bash
    docker run --name apache httpd
    ```

    ![alt text](../img/docker-run2.png "docker run")

13. Check the number of images running on the host 

    Run the command:
    ```bash
    docker images
    ```

    ![alt text](../img/docker-img3.png "docker run")

14. Start the apache container again (if stopped)

    Run the command:
    ```bash
    docker start apache
    ```

    ![alt text](../img/docker-start.png "docker start")

15. Check system-wide information for Docker.

    Run the command:
    ```bash
    docker info
    ```

    ![alt text](../img/docker-info.png "docker info")

16. Log into a Docker registry
    Run the command:
    ```bash
    docker login
    ```

    ![alt text](../img/docker-login.png "docker login")

17. Build a docker image 
    
    **Create python file:** `vi index.py`
    
    (Press `i` to edit, paste content, `Esc` then `:wq!` to save)
    ```python
    from flask import Flask
    app = Flask(__name__)

    @app.route("/")
    def hello():
        return "Welcome to AKS Training"

    if __name__ == "__main__":
        app.run(host="0.0.0.0", port=int("5000"), debug=True)
    ```

    **Create Dockerfile:** `vi Dockerfile`

    ```Dockerfile
    FROM python:alpine3.7
    COPY . /app
    WORKDIR /app
    RUN pip install flask
    EXPOSE 5000
    CMD python ./index.py
    ```
    
    *Note: Modified to simply pip install flask directly to avoid creating extra file if desired, or ensure `requirements.txt` is created as below.*

    **Create requirements file:** `vi requirements.txt`
    Enter `flask` and save.

    **Build the container:**
    ```bash
    docker build -t pythonapp .
    ```  

    **Run the container:**
    ```bash
    docker run -d -p 5000:5000 pythonapp
    ```

    ![alt text](../img/docker-run3.png "docker run")

    **Confirm by curling the URL:**
    ```bash
    curl http://localhost:5000
    ```

    ![alt text](../img/curl2.png "curl")

18. Delete the apache image
    ```bash
    docker stop <container-id>
    docker rm <container-id>
    docker rmi -f <image-id>
    ```
    ![alt text](../img/docker-delete.png "docker delete")


## Lab 2 – Kubernetes (Manual Setup)

We will setup a kubernetes cluster manually on Azure VMs.

### 1. Create VMs on Azure
Use Cloud Shell (https://shell.azure.com) or your local Azure CLI.

**Create a resource group:**
```bash
az group create -n CustomKubeCluster -l eastus
```

**Create Virtual Network:**
```bash
az network vnet create -g CustomKubeCluster -n KubeVNet --address-prefix 172.0.0.0/16 --subnet-name MySubnet --subnet-prefix 172.0.0.0/24
```

**Create Master Node (Public IP):**
```bash
az vm create -g "CustomKubeCluster" -n "kube-master" --image "Ubuntu2204" --size Standard_B2s --os-disk-size-gb 30 --admin-username "demouser" --admin-password "Demouser@123" --public-ip-address-dns-name kubeadm-master
```

**Create Two Worker Nodes (Public IPs):**
```bash
az vm create -g "CustomKubeCluster" -n "kube-worker-1" --image "Ubuntu2204" --size Standard_B2s --os-disk-size-gb 30 --admin-username "demouser" --admin-password "Demouser@123" --public-ip-address-dns-name kubeadm-worker-1

az vm create -g "CustomKubeCluster" -n "kube-worker-2" --image "Ubuntu2204" --size Standard_B2s --os-disk-size-gb 30 --admin-username "demouser" --admin-password "Demouser@123" --public-ip-address-dns-name kubeadm-worker-2
```
*Note: Updated image to `Ubuntu2204` (LTS) and increased disk size slightly.*

### 2. Install Packages (Run on Master and ALL Workers)

SSH into each node to run these commands.

**Load Kernel Modules:**
```bash
cat <<EOF | sudo tee /etc/modules-load.d/k8s.conf
overlay
br_netfilter
EOF

sudo modprobe overlay
sudo modprobe br_netfilter
```

**Configure Sysctl:**
```bash
cat <<EOF | sudo tee /etc/sysctl.d/k8s.conf
net.bridge.bridge-nf-call-iptables  = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.ip_forward                 = 1
EOF

sudo sysctl --system
```

**Install Containerd:**
```bash
# Add Docker's official GPG key:
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

# Add the repository to Apt sources:
echo \
  "deb [arch=\"$(dpkg --print-architecture)\" signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y containerd.io
```

**Configure Containerd:**
```bash
sudo mkdir -p /etc/containerd
containerd config default | sudo tee /etc/containerd/config.toml
# IMPORTANT: Set SystemdCgroup to true
sudo sed -i 's/SystemdCgroup = false/SystemdCgroup = true/g' /etc/containerd/config.toml
sudo systemctl restart containerd
```

**Disable Swap:** (Must be done for Kubelet to work)
```bash
sudo swapoff -a
sudo sed -i '/ swap / s/^\(.*\)$/#\1/g' /etc/fstab
```

### 3. Install Kubeadm, Kubelet, and Kubectl (All Nodes)
*Using updated `pkgs.k8s.io` community repository.*

```bash
sudo apt-get update
# apt-transport-https may be a dummy package; if so, you can skip that package
sudo apt-get install -y apt-transport-https ca-certificates curl gpg

# Download the public signing key for the Kubernetes package repositories
# If the directory `/etc/apt/keyrings` does not exist, it should be created before the curl command
mkdir -p -m 755 /etc/apt/keyrings
curl -fsSL https://pkgs.k8s.io/core:/stable:/v1.29/deb/Release.key | sudo gpg --dearmor -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg

# Add the Kubernetes apt repository
echo 'deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/v1.29/deb/ /' | sudo tee /etc/apt/sources.list.d/kubernetes.list

# Update apt package index, install kubelet, kubeadm and kubectl, and pin their version
sudo apt-get update
sudo apt-get install -y kubelet kubeadm kubectl
sudo apt-mark hold kubelet kubeadm kubectl
```

### 4. Initialize Cluster (Master Node Only)

```bash
sudo kubeadm init --pod-network-cidr=192.168.0.0/16
```

**Set up local kubeconfig:**
```bash
mkdir -p $HOME/.kube
sudo cp -i /etc/kubernetes/admin.conf $HOME/.kube/config
sudo chown $(id -u):$(id -g) $HOME/.kube/config
```

**Install Calico Network Add-on:**
```bash
kubectl create -f https://raw.githubusercontent.com/projectcalico/calico/v3.27.0/manifests/tigera-operator.yaml
kubectl create -f https://raw.githubusercontent.com/projectcalico/calico/v3.27.0/manifests/custom-resources.yaml
```
*(Alternatively, for simple setup without operator:)*
```bash
kubectl apply -f https://docs.projectcalico.org/manifests/calico.yaml
```

**Check Pods:**
```bash
kubectl get pods -n kube-system
```

### 5. Join Worker Nodes

On the **Master Node**, get the join command:
```bash
kubeadm token create --print-join-command
```

On **Each Worker Node**, run the command output from above (starts with `sudo kubeadm join ...`).

### 6. Verify Cluster

On the **Master Node**:
```bash
kubectl get nodes
```
