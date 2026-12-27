PYTHON ?= python3
PIP ?= pip
IMAGE ?= azure-ai-search-rag-adapter:dev
APP_ENV ?= local
export APP_ENV

.PHONY: install lint format typecheck security test eval terraform-check docker-build run

install:
	$(PIP) install -e ".[dev]"
	pre-commit install

lint:
	ruff check .
	ruff format --check .

format:
	ruff format .

typecheck:
	mypy src evals

security:
	bandit -r src -q

test:
	pytest -q

eval:
	$(PYTHON) evals/run_offline.py

terraform-check:
	terraform fmt -check -recursive infra/terraform
	cd infra/terraform/modules/ai_search && terraform init -backend=false && terraform validate
	cd infra/terraform/examples/free_f0 && terraform init -backend=false && terraform validate

docker-build:
	docker build -t $(IMAGE) .

run:
	$(PYTHON) -m azure_ai_search_rag_adapter --help
