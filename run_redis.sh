#!/usr/bin/env sh
set -eu

REDIS_PASSWORD="${AURA_REDIS_PASSWORD:-aura-dev-redis-password}"

docker run --rm --name aura-redis -d -p 6379:6379 redis:7-alpine \
  redis-server --requirepass "$REDIS_PASSWORD"
