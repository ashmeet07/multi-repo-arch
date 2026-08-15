# AI service: Flask + local Ollama

This service exposes `POST /v1/chat` and forwards the prompt to an Ollama model running on the developer machine. It deliberately does **not** run Ollama inside Kubernetes, so model files and GPU setup stay local.

## Run it

```sh
ollama pull llama3.2
ollama serve # only if the Ollama desktop app is not already serving
ollama list
kubectl cluster-info
make deploy
make port-forward
curl -X POST http://localhost:8080/v1/chat -H 'content-type: application/json' -d '{"prompt":"Explain Kubernetes in one sentence."}'
```

For Docker Desktop Kubernetes, the default `http://host.docker.internal:11434` reaches Ollama on the Mac. With minikube deploy using `--set ollama.baseUrl=http://host.minikube.internal:11434`.

`make deploy` builds an image into the Docker Desktop image store and Helm deploys it with `imagePullPolicy: Never`; it is intended for a local Docker Desktop Kubernetes cluster.

The same application can be deployed with the fully configured Kustomize development overlay:

```sh
make deploy-kustomize
kubectl -n ollama-development port-forward service/ai-service 8080:80
```

Use Helm *or* Kustomize for a deployment, not both at the same time; they use different namespaces so you can compare the two approaches safely.

The deploy command waits for the ready probe, so it fails if Kubernetes cannot reach Ollama. For minikube use:

```sh
helm upgrade --install ai-service ./helm --namespace ollama-demo --create-namespace \
  --set ollama.baseUrl=http://host.minikube.internal:11434
```

To expose it through an installed ingress controller, enable the optional chart resource with `--set ingress.enabled=true --set ingress.host=ai-service.local` and map that hostname to the ingress controller address on your machine.

## CI/CD flow

The workflow in `.github/workflows/deploy-local.yml` runs tests on every push to `main`; after tests pass, its deploy job requires a self-hosted runner on this machine (or another machine that can access the local cluster). Give that runner the `local-kubernetes` label and access to Docker, kubectl, and Helm. A GitHub-hosted runner cannot access your laptop's Kubernetes or Ollama service.

Flow: `git push` → test → local runner builds `ai-service:local` → Helm upgrade waits for `/readyz` → Flask sends prompts to local Ollama.
