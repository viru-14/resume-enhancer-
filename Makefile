# NxtWave Resume Enhancer — developer entry points.
# Backend commands run through uv (backend/.venv); frontend through npm.

SHELL := /bin/zsh
BACKEND := backend
FRONTEND := frontend

.PHONY: help bootstrap be-install fe-install services-up services-down services-status \
        migrate makemigrations seed be-run worker fe-run \
        test be-test fe-test lint be-lint fe-lint fmt

help:  ## List available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

bootstrap: be-install fe-install  ## Install all dependencies + create backend/.env if missing
	@test -f $(BACKEND)/.env || (cp $(BACKEND)/.env.example $(BACKEND)/.env && echo "Created $(BACKEND)/.env — set DJANGO_SECRET_KEY before running the server")

be-install:  ## Sync backend dependencies into backend/.venv
	cd $(BACKEND) && uv sync

fe-install:  ## Install frontend dependencies
	cd $(FRONTEND) && npm install

services-up:  ## Start local PostgreSQL + Redis (user-scoped installs in ~/.local)
	scripts/dev_services.sh up

services-down:  ## Stop local PostgreSQL + Redis
	scripts/dev_services.sh down

services-status:  ## Show local service status
	scripts/dev_services.sh status

migrate:  ## Apply database migrations
	cd $(BACKEND) && uv run python manage.py migrate

makemigrations:  ## Create new migrations from model changes
	cd $(BACKEND) && uv run python manage.py makemigrations

seed:  ## Seed development fixtures (demo student + admin)
	cd $(BACKEND) && uv run python manage.py seed_dev

be-run:  ## Run the Django development server (:8000)
	cd $(BACKEND) && uv run python manage.py runserver

worker:  ## Run the Celery worker
	cd $(BACKEND) && uv run celery -A config worker --loglevel=info

fe-run:  ## Run the Vite development server (:5173)
	cd $(FRONTEND) && npm run dev

be-test:  ## Run backend tests
	cd $(BACKEND) && uv run pytest

fe-test:  ## Run frontend tests
	cd $(FRONTEND) && npm run test

test: be-test fe-test  ## Run all tests

be-lint:  ## Lint + format-check backend
	cd $(BACKEND) && uv run ruff check . && uv run ruff format --check .

fe-lint:  ## Lint + format-check frontend
	cd $(FRONTEND) && npm run lint && npm run format:check

lint: be-lint fe-lint  ## Lint everything (what CI runs)

fmt:  ## Auto-format backend + frontend
	cd $(BACKEND) && uv run ruff check --fix . && uv run ruff format .
	cd $(FRONTEND) && npm run format
