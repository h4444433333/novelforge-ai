#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
BACKEND_HOST="${BACKEND_HOST:-127.0.0.1}"
FRONTEND_HOST="${FRONTEND_HOST:-127.0.0.1}"
BACKEND_RELOAD="${BACKEND_RELOAD:-true}"
KILL_EXISTING_SERVICES="${KILL_EXISTING_SERVICES:-false}"

is_truthy() {
  local normalized
  normalized="$(printf '%s' "${1:-}" | tr '[:upper:]' '[:lower:]')"
  case "$normalized" in
    1|true|yes|y|on) return 0 ;;
    *) return 1 ;;
  esac
}

list_port_processes() {
  local port="$1"
  lsof -ti tcp:"$port" -sTCP:LISTEN 2>/dev/null || true
}

describe_port_processes() {
  local port="$1"
  lsof -nP -iTCP:"$port" -sTCP:LISTEN 2>/dev/null || true
}

release_port_if_needed() {
  local port="$1"
  local service_name="$2"
  local pids
  pids="$(list_port_processes "$port")"
  if [[ -z "$pids" ]]; then
    echo "${service_name}端口 $port 可用"
    return 0
  fi

  echo "检测到${service_name}端口 $port 已被占用："
  describe_port_processes "$port"

  if ! is_truthy "$KILL_EXISTING_SERVICES"; then
    echo "默认不会强制关闭已有进程。"
    echo "请手动释放端口、调整端口号，或设置 KILL_EXISTING_SERVICES=true 后重试。"
    return 1
  fi

  echo "KILL_EXISTING_SERVICES=true，尝试关闭端口 $port 上的进程: $pids"
  kill -TERM $pids 2>/dev/null || true
  sleep 1

  local remain
  remain="$(list_port_processes "$port")"
  if [[ -n "$remain" ]]; then
    echo "端口 $port 仍有残留进程，执行强制关闭: $remain"
    kill -KILL $remain 2>/dev/null || true
  fi

  remain="$(list_port_processes "$port")"
  if [[ -n "$remain" ]]; then
    echo "端口 $port 仍被占用，请手动处理后重试。"
    return 1
  fi

  return 0
}

cleanup() {
  echo
  echo "正在停止本次启动的服务..."
  if [[ -n "${BACKEND_PID:-}" ]] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    kill -TERM "$BACKEND_PID" 2>/dev/null || true
  fi
  if [[ -n "${FRONTEND_PID:-}" ]] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
    kill -TERM "$FRONTEND_PID" 2>/dev/null || true
  fi
}

trap cleanup EXIT INT TERM

echo "启动前检查目标端口..."
release_port_if_needed "$BACKEND_PORT" "后端"
release_port_if_needed "$FRONTEND_PORT" "前端"

cd "$ROOT_DIR"

BACKEND_ARGS=(-m uvicorn src.main:app --host "$BACKEND_HOST" --port "$BACKEND_PORT")
if is_truthy "$BACKEND_RELOAD"; then
  BACKEND_ARGS+=(--reload)
fi

echo "启动后端服务: http://${BACKEND_HOST}:${BACKEND_PORT}"
python "${BACKEND_ARGS[@]}" &
BACKEND_PID=$!

echo "启动前端服务: http://${FRONTEND_HOST}:${FRONTEND_PORT}"
(
  cd frontend
  npm run dev -- --hostname "$FRONTEND_HOST" -p "$FRONTEND_PORT"
) &
FRONTEND_PID=$!

echo "服务已启动（按 Ctrl+C 停止）"
wait "$BACKEND_PID" "$FRONTEND_PID"
