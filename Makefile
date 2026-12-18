API_DIR := apps/api
WEB_DIR := apps/web
API_TYPES_DIR := packages/api-types
OPENAPI_SCHEMA := $(API_TYPES_DIR)/openapi.json

.PHONY: fmt lint test verify \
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

api-fmt:
	cd $(API_DIR) && uv run ruff format .
	cd $(API_DIR) && uv run ruff check --fix .

api-lint:
	cd $(API_DIR) && uv run ruff format --check .
	cd $(API_DIR) && uv run ruff check .

api-typecheck:
	cd $(API_DIR) && uv run pyright

api-test:
	cd $(API_DIR) && uv run pytest

api-dev:
	cd $(API_DIR) && uv run api-dev

api-openapi:
	cd $(API_DIR) && uv run python scripts/export_openapi.py ../../$(OPENAPI_SCHEMA)

types-generate: api-openapi
	bun run --filter @pets/api-types generate

web-install:
	bun install

web-dev:
	bun run --filter @pets/web dev

web-check:
	bun run --filter @pets/web check

web-lint:
	bun run --filter @pets/web lint

web-build:
	bun run --filter @pets/web build

web-test:
	bun run --filter @pets/web test

infra-up:
	docker compose -f infra/compose.yaml up -d

infra-down:
	docker compose -f infra/compose.yaml down

infra-logs:
	docker compose -f infra/compose.yaml logs -f postgres

hooks-install:
	git config core.hooksPath .githooks
	chmod +x .githooks/pre-commit .githooks/pre-push
