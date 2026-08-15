NAMESPACE ?= ollama-platform
SERVICES := frontend-service gateway-service auth-service conversation-service storage-service model-service

.PHONY: build deploy verify port-forward clean

build:
	@for service in $(SERVICES); do docker build -t $$service:local ./$$service; done

deploy: build
	helm upgrade --install ollama-platform ./helm/ollama-platform --namespace $(NAMESPACE) --create-namespace --wait --timeout 5m

verify:
	@for deployment in frontend gateway auth conversation storage model; do \
		kubectl -n $(NAMESPACE) rollout status deployment/$${deployment}-service --timeout=5m; \
	done
	kubectl -n $(NAMESPACE) get pods,services,ingress

port-forward:
	kubectl -n $(NAMESPACE) port-forward service/gateway-service 8080:8080

clean:
	helm uninstall ollama-platform --namespace $(NAMESPACE)
