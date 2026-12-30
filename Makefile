.PHONY: up down logs migrate test lint fmt

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f

migrate:
	docker compose exec api alembic upgrade head

test:
	cd backend && pytest

lint:
	cd backend && ruff check app tests && mypy app

fmt:
	cd backend && black app tests && ruff check --fix app tests
