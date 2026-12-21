API_DIR := apps/api
WEB_DIR := apps/web
API_TYPES_DIR := packages/api-types
OPENAPI_SCHEMA := $(API_TYPES_DIR)/openapi.json

.PHONY: fmt lint test verify dev dev-setup dev-down \
	api-fmt api-lint api-typecheck api-test api-dev api-openapi \
	types-generate \
	web-install web-dev web-check web-lint web-build web-test \
	infra-up infra-down infra-logs \
	hooks-install

fmt: api-fmt

lint: api-lint web-lint

test: api-test web-test

# The Playwright suite builds the frontend before starting the preview servers.
verify: api-lint api-typecheck api-test types-generate web-check web-lint web-test

dev: dev-setup
	@echo "Pets Board  http://127.0.0.1:5173/"
	@echo "API         http://127.0.0.1:8000/health/db"
	@echo "Mailpit     http://127.0.0.1:8025/"
	bun run --parallel api:dev web:dev

dev-setup: infra-up
	cd $(API_DIR) && uv sync --locked
	bun install --frozen-lockfile
	cd $(API_DIR) && uv run --locked alembic upgrade head
	cd $(API_DIR) && uv run --locked python -m scripts.seed_dev_categories

dev-down: infra-down

api-fmt:
	cd $(API_DIR) && uv run --locked ruff format .
	cd $(API_DIR) && uv run --locked ruff check --fix .

api-lint:
	cd $(API_DIR) && uv run --locked ruff format --check .
	cd $(API_DIR) && uv run --locked ruff check .

api-typecheck:
	cd $(API_DIR) && uv run --locked pyright

api-test: infra-up
	cd $(API_DIR) && uv run --locked pytest

api-dev:
	cd $(API_DIR) && uv run api-dev

api-openapi:
	cd $(API_DIR) && uv run --locked python scripts/export_openapi.py ../../$(OPENAPI_SCHEMA)

types-generate: api-openapi
	bun run --filter @pets/api-types generate

web-install:
	bun install

web-dev:
	bun run web:dev

web-check:
	bun run --filter @pets/web check

web-lint:
	bun run --filter @pets/web lint

web-build:
	bun run --filter @pets/web build

web-test:
	bun run --filter @pets/web test

infra-up:
	docker compose -f infra/compose.yaml up -d --wait --wait-timeout 60

infra-down:
	docker compose -f infra/compose.yaml down

infra-logs:
	docker compose -f infra/compose.yaml logs -f postgres

hooks-install:
	git config core.hooksPath .githooks
	chmod +x .githooks/pre-commit .githooks/pre-push
