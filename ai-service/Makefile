IMAGE ?= ai-service:local
NAMESPACE ?= ollama-demo

.PHONY: test build deploy deploy-kustomize port-forward
test:
	python3 -m pytest

build:
	docker build -t $(IMAGE) .

deploy: build
	helm upgrade --install ai-service ./helm --namespace $(NAMESPACE) --create-namespace --wait --set image.repository=$(word 1,$(subst :, ,$(IMAGE))) --set image.tag=$(or $(word 2,$(subst :, ,$(IMAGE))),local)

deploy-kustomize: build
	kubectl apply -k kubernetes/overlays/development
	kubectl -n ollama-development rollout status deployment/ai-service

port-forward:
	kubectl -n $(NAMESPACE) port-forward service/ai-service-ai-service 8080:80
