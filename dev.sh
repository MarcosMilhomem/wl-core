#!/usr/bin/env bash
# Gestão+ — entrypoint de desenvolvimento.
# Funciona em Git Bash (Windows) e em Linux/macOS, com ou sem `make`.
# Uso: ./dev.sh <comando>
set -euo pipefail
cd "$(dirname "$0")"

if [ -d backend/.venv/Scripts ]; then VBIN=backend/.venv/Scripts; else VBIN=backend/.venv/bin; fi
PY="$PWD/$VBIN/python"
# O gerador do Prisma procura `prisma-client-py` no PATH; sem isto, `generate` falha.
export PATH="$PWD/$VBIN:$PATH"

setup() {
  python -m venv backend/.venv
  "$PY" -m pip install --upgrade pip
  "$PY" -m pip install -r backend/requirements-dev.txt
  generate
  (cd web && npm install)
}

generate() { (cd backend && "$PY" -m prisma generate); }
migrate()  { (cd backend && "$PY" -m prisma migrate dev); }

db-test() {
  : "${GESTAO_TEST_DATABASE_URL:?defina GESTAO_TEST_DATABASE_URL antes}"
  (cd backend && DATABASE_URL="$GESTAO_TEST_DATABASE_URL" "$PY" -m prisma db push --skip-generate)
}

test-api() { (cd backend && "$PY" -m pytest -q); }
test-web() { (cd web && npm test); }
test-all() { test-api; test-web; }

dev-api() { (cd backend && "$PY" -m uvicorn app.main:app --reload --port 8000); }
dev-web() { (cd web && npm run dev); }
dev()     { dev-api & dev-web; wait; }

case "${1:-test}" in
  setup)    setup ;;
  generate) generate ;;
  migrate)  migrate ;;
  db-test)  db-test ;;
  test)     test-all ;;
  test-api) test-api ;;
  test-web) test-web ;;
  dev)      dev ;;
  dev-api)  dev-api ;;
  dev-web)  dev-web ;;
  *) echo "comandos: setup generate migrate db-test test test-api test-web dev dev-api dev-web" >&2; exit 2 ;;
esac
