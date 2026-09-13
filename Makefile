.PHONY: install lint format typecheck test test-integration check up down migrate

install:
	python -m pip install -e ".[dev]"

lint:
	ruff check .

format:
	ruff format .
	ruff check --fix .

typecheck:
	mypy

test:
	pytest -m "not integration" --cov=atlas --cov-report=term-missing

test-integration:
	pytest -m integration

check: lint typecheck test

up:
	docker compose up --build

down:
	docker compose down

migrate:
	alembic upgrade head

