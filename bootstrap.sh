#!/usr/bin/env bash
# Gestão+ — preparação do banco, uma vez só.
#
# Uso (Git Bash):
#   PGSENHA='sua-senha-do-postgres' ./bootstrap.sh
#
# Cria os bancos de desenvolvimento e de teste, escreve backend/.env, aplica o schema
# e roda a suíte inteira. Depois disto, `./dev.sh dev` sobe o sistema.
set -euo pipefail
cd "$(dirname "$0")"

: "${PGSENHA:?defina PGSENHA com a senha do usuario postgres: PGSENHA='...' ./bootstrap.sh}"
PGUSUARIO="${PGUSUARIO:-postgres}"
PGHOST="${PGHOST:-localhost}"
PGPORTA="${PGPORTA:-5432}"

# psql não costuma estar no PATH do Git Bash no Windows; procura nas instalações padrão.
if command -v psql >/dev/null 2>&1; then
  PSQL=psql
else
  PSQL=$(ls -d "/c/Program Files/PostgreSQL"/*/bin/psql.exe 2>/dev/null | sort -r | head -1 || true)
fi
[ -n "${PSQL:-}" ] || { echo "psql não encontrado. Instale o cliente do PostgreSQL." >&2; exit 1; }

export PGPASSWORD="$PGSENHA"
url() { echo "postgresql://${PGUSUARIO}:${PGSENHA}@${PGHOST}:${PGPORTA}/$1"; }

echo "==> conferindo o acesso ao PostgreSQL"
"$PSQL" -U "$PGUSUARIO" -h "$PGHOST" -p "$PGPORTA" -d postgres -tAc 'SELECT 1' >/dev/null

echo "==> criando os bancos (ignora se já existirem)"
for banco in gestao_plus gestao_plus_test; do
  existe=$("$PSQL" -U "$PGUSUARIO" -h "$PGHOST" -p "$PGPORTA" -d postgres -tAc \
    "SELECT 1 FROM pg_database WHERE datname='$banco'")
  if [ "$existe" = "1" ]; then
    echo "    $banco já existe"
  else
    "$PSQL" -U "$PGUSUARIO" -h "$PGHOST" -p "$PGPORTA" -d postgres -c "CREATE DATABASE $banco" >/dev/null
    echo "    $banco criado"
  fi
done

echo "==> escrevendo backend/.env"
if [ -f backend/.env ]; then
  echo "    backend/.env já existe — preservado (apague se quiser regerar)"
else
  # JWT_SECRET aleatório: o padrão do código é 'dev-only-change-me' e não serve nem aqui.
  SEGREDO=$(head -c 32 /dev/urandom | base64 | tr -d '\n/+=' | head -c 40)
  cat > backend/.env <<EOF
DATABASE_URL=$(url gestao_plus)
GESTAO_TEST_DATABASE_URL=$(url gestao_plus_test)
JWT_SECRET=${SEGREDO}
EOF
  echo "    backend/.env criado (está no .gitignore)"
fi

if [ -d backend/.venv/Scripts ]; then VBIN=backend/.venv/Scripts; else VBIN=backend/.venv/bin; fi
PY="$PWD/$VBIN/python"
export PATH="$PWD/$VBIN:$PATH"

echo "==> aplicando o schema nos dois bancos"
(cd backend && DATABASE_URL="$(url gestao_plus)" "$PY" -m prisma db push --skip-generate --accept-data-loss)
(cd backend && DATABASE_URL="$(url gestao_plus_test)" "$PY" -m prisma db push --skip-generate --accept-data-loss)

echo "==> rodando a suíte completa"
export GESTAO_TEST_DATABASE_URL="$(url gestao_plus_test)"
(cd backend && "$PY" -m pytest -q)
(cd web && npm test)

cat <<'FIM'

==> pronto.

Suba o sistema com:
    ./dev.sh dev

  API   http://localhost:8000/docs
  Web   http://localhost:3000

Crie a primeira empresa por POST /auth/registro (pela página /docs da API, ou pelo
formulário de login depois de registrar). O painel pede um login existente.
FIM
