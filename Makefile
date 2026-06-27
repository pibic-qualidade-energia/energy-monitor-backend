.PHONY: up down logs test lint migration migrate

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f api

test:
	docker compose exec api pytest

lint:
	docker compose exec api ruff check .

migration:
	docker compose exec api alembic revision --autogenerate -m "$(m)"

migrate:
	docker compose exec api alembic upgrade head
