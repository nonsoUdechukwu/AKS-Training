# DAY 2 LABS

## Lab 1 – Kubernetes Resources

For these labs, you can use:
*   **[Killercoda Playground](https://killercoda.com/play/kubernetes)** (Recommended free browser-based cluster)
*   **[Play with Kubernetes](https://labs.play-with-k8s.com/)**
*   Or your own **Local Cluster** (from Day 1).

### 1.1 Create a Redis pod
We will create a pod using both imperative and declarative methods.

**Imperative method (kubectl):**
```bash
kubectl run redis --image=redis
```

![alt text](../img/kubernetes_imperative_pod.png "kubernetes_Pod")

**Declarative method (YAML):**

Create a file `redis-pod.yaml`:
```bash
vi redis-pod.yaml
```
*(Press `i`, paste content, `Esc` then `:wq!`)*

```yaml
apiVersion: v1
kind: Pod
metadata:
    name: redis
spec:
    containers:
    - name: redis
      image: redis
```

**Create the pod:**
```bash
kubectl create -f redis-pod.yaml
```

**Check created pods:**
```bash
kubectl get pods
```

### 1.2 Create a ReplicaSet
Create a ReplicaSet of three pods using nginx as your image.

Create file `replica-nginx.yaml`:
```bash
vi replica-nginx.yaml
```

```yaml
apiVersion: apps/v1
kind: ReplicaSet
metadata:
  name: nginx
  labels:
    app: nginx
    tier: frontend
spec:
  # modify replicas according to your case
  replicas: 3
  selector:
    matchLabels:
      tier: frontend
  template:
    metadata:
      labels:
        tier: frontend
    spec:
      containers:
        - name: nginx
          image: nginx
```

**Create the ReplicaSet:**
```bash
kubectl create -f replica-nginx.yaml
```

**Check created pods:**
```bash
kubectl get pods
```

### 1.3 Create a Deployment
Create a deployment of 5 replicas using nginx as your image.

Create file `nginx-deployment.yaml`:
```bash
vi nginx-deployment.yaml
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-deployment
  labels:
    app: nginx
spec:
  replicas: 5
  selector:
    matchLabels:
      app: nginx
  template:
    metadata:
      labels:
        app: nginx
    spec:
      containers:
        - name: nginx
          image: nginx:1.14.2
          ports:
            - containerPort: 80
```

**Create the Deployment:**
```bash
kubectl create -f nginx-deployment.yaml
```

![alt text](../img/kub-deployment.png "deployment")

### 1.4 Create a Service
Create a service to expose an nginx pod.

Create file `service.yaml`:
```bash
vi service.yaml
```

```yaml
apiVersion: v1
kind: Service
metadata:
  name: my-service
spec:
  selector:
    app: nginx # Ensure this matches your deployment labels
  ports:
    - protocol: TCP
      port: 80
      targetPort: 80
```
*(Note: matched selector to `app: nginx` from previous step)*

**Create the Service:**
```bash
kubectl create -f service.yaml
```

![alt text](../img/kub-services.png "deployment")

---
**[< Back to Day 1](../day%201/README.md) | [Next: Day 3 (AKS) >](../day3/README.md)**