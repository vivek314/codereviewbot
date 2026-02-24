# ── CodeReviewBot — Developer Shortcuts ──────────────────────────────────────

.PHONY: help install infra-up infra-down dev worker lint typecheck test \
        test-cov eval clean

help:  ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

install:  ## Install all dependencies
	pip install -r requirements.txt -r requirements-dev.txt

infra-up:  ## Start postgres, redis, qdrant
	docker compose up -d postgres redis qdrant

infra-down:  ## Stop and remove all containers
	docker compose down

dev:  ## Start API server with hot-reload
	uvicorn app.main:app --reload --port 8000

worker:  ## Start the background worker
	python -m app.worker

lint:  ## Lint and auto-fix with ruff
	ruff check . --fix

typecheck:  ## Run mypy type checker
	mypy app/

test:  ## Run the test suite
	pytest tests/ -v

test-cov:  ## Run tests with coverage report
	pytest tests/ --cov=app --cov-report=term-missing --cov-report=xml

eval:  ## Run the evaluation suite (Phase 4+)
	python -m evals.run_eval

clean:  ## Remove caches and build artifacts
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .ruff_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
