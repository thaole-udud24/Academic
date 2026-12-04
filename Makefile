.PHONY: init-env up down reset test seed-logs

init-env:
	./scripts/init-env.sh

up: init-env
	docker compose up --build -d
	docker compose ps

down:
	docker compose down

reset:
	docker compose down -v

test:
	pytest -q tests
