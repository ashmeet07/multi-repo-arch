# Multi-service local Ollama platform

This is a deliberately small production-shaped application. It separates public access, authentication, conversation orchestration, durable storage, and local model access while keeping Ollama and its model files on the developer machine.

```text
Browser → frontend-service → gateway-service → auth-service
                                      └────→ conversation-service → storage-service
                                                               └──→ model-service → local Ollama
```

## Local deployment

Prerequisites: Docker Desktop Kubernetes, Helm, kubectl, Ollama, and an ingress controller (for example ingress-nginx).

```sh
ollama pull llama3.2
make deploy
make verify
```

Add the controller address to `/etc/hosts` for `frontend.local` and `gateway.local` (on Docker Desktop this is typically `127.0.0.1`). Open `http://frontend.local`, register, sign in, and send a prompt. Alternatively run `make port-forward` and call the gateway at `http://localhost:8080`.

The Helm release uses local images and `imagePullPolicy: Never`. It is for Docker Desktop Kubernetes; with minikube override `ollama.baseUrl=http://host.minikube.internal:11434`.

`make deploy` waits until every API is ready. Readiness is dependency-aware: the auth and storage services verify their SQLite volumes, the model service verifies Ollama, conversation verifies storage and model, and the gateway verifies auth and conversation. If the command times out, inspect the exact blocker with:

```sh
kubectl -n ollama-platform get pods
kubectl -n ollama-platform describe pod <pod-name>
kubectl -n ollama-platform logs deployment/model-service
```

## Delivery flow

Every service is independently image-buildable. A real CI pipeline should test and scan each changed service, publish immutable image tags to a registry, then update the Helm image tags in a GitOps repository. For this local lab, a self-hosted GitHub Actions runner runs `make deploy` after tests so it can reach the laptop’s Docker daemon, Kubernetes cluster, and Ollama process.

Never use the default `auth.tokenSecret` beyond local development. Set it from a CI secret or an external secret manager in a real environment.
