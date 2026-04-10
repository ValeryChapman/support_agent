DOCKER_COMPOSE_PATH=./docker/docker-compose.yml
ENV_FILE=.env

build:
	docker compose -f $(DOCKER_COMPOSE_PATH) --env-file $(ENV_FILE) build --no-cache

up:
	docker compose -f $(DOCKER_COMPOSE_PATH) --env-file $(ENV_FILE) up

start:
	docker compose -f $(DOCKER_COMPOSE_PATH) --env-file $(ENV_FILE) up --build

down:
	docker compose -f $(DOCKER_COMPOSE_PATH) --env-file $(ENV_FILE) down

postgres-up:
	docker compose -f $(DOCKER_COMPOSE_PATH) --env-file $(ENV_FILE) up postgres

