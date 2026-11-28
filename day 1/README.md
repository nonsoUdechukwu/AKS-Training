# Day 1: Docker and Python

An image packages the application and its runtime. A container is a running
instance of that image. Here you'll build an image and publish its HTTP port to
your own machine.

## 1. Check Docker and build the image

Run from the repository root. `docker version` should show both a client and a
server. If the server is missing, start Docker Desktop or the Docker daemon.

```bash
docker version
docker build --tag aks-training/web:0.1.0 "day 1"
docker image ls aks-training/web
```

The [Dockerfile](Dockerfile) starts with the official Python slim image, copies
the app, sets a non-root user, and runs Python directly. The app uses the
standard library, so there is no package-install step. This simple HTTP server
is for the lab, not for internet-facing production use.

## 2. Run and inspect the container

```bash
docker run --detach --name aks-training-web \
  --publish 127.0.0.1:8080:8080 \
  --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  aks-training/web:0.1.0
docker container ls --filter name=aks-training-web
```

The published port is `8080` on your machine, mapped to `8080` in the
container. Binding the host side to `127.0.0.1` keeps it local. `EXPOSE` in the
Dockerfile documents the container port; it does not publish it.

```bash
curl --fail --show-error --silent --retry 5 --retry-all-errors --retry-delay 1 \
  http://127.0.0.1:8080/
curl --fail --show-error --silent http://127.0.0.1:8080/readyz
curl --fail --show-error --silent http://127.0.0.1:8080/livez
docker logs aks-training-web
```

Expect `Welcome to AKS Training` followed by `ok` for each health check. If
the port is taken, change the first `8080` in `--publish` and in the `curl`
URLs. If the container exits or the first request connects too soon, check
`docker container ls -a` and `docker logs aks-training-web` before retrying.

## 3. Clean up

```bash
docker stop aks-training-web
docker rm aks-training-web
```

Keep the image for [Day 2](../day%202/README.md). After the local labs, remove
it with `docker image rm aks-training/web:0.1.0` if you no longer need it.
