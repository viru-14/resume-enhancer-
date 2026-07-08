#!/usr/bin/env bash
# Manage the user-scoped development services (PostgreSQL + Redis).
#
# These were installed without admin rights under ~/.local:
#   PostgreSQL: ~/.local/pgsql          (data dir: ~/.local/var/postgres)
#   Redis:      ~/.local/bin/redis-*    (config:   ~/.local/etc/redis.conf)
#
# Prefer Docker? infra/docker-compose.dev.yml starts the same services instead.
set -euo pipefail

PG_BIN="$HOME/.local/pgsql/bin"
PG_DATA="$HOME/.local/var/postgres"
PG_LOG="$HOME/.local/var/log/postgres.log"
REDIS_CONF="$HOME/.local/etc/redis.conf"
REDIS_BIN="$HOME/.local/bin"

pg_running() { "$PG_BIN/pg_ctl" -D "$PG_DATA" status >/dev/null 2>&1; }
redis_running() { "$REDIS_BIN/redis-cli" ping >/dev/null 2>&1; }

case "${1:-status}" in
  up)
    pg_running || "$PG_BIN/pg_ctl" -D "$PG_DATA" -l "$PG_LOG" start
    redis_running || "$REDIS_BIN/redis-server" "$REDIS_CONF"
    echo "postgres: running"
    echo "redis:    $("$REDIS_BIN/redis-cli" ping)"
    ;;
  down)
    redis_running && "$REDIS_BIN/redis-cli" shutdown nosave 2>/dev/null || true
    pg_running && "$PG_BIN/pg_ctl" -D "$PG_DATA" stop -m fast || true
    echo "services stopped"
    ;;
  status)
    pg_running && echo "postgres: running" || echo "postgres: stopped"
    redis_running && echo "redis:    running" || echo "redis:    stopped"
    ;;
  *)
    echo "usage: $0 {up|down|status}" >&2
    exit 1
    ;;
esac
