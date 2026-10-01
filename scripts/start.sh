#!/usr/bin/env bash
# Prepara e inicia o AlterLife Studio em Linux/macOS.
# Uso: scripts/start.sh [--porta 8742] [--sem-navegador] [--reinstalar] [--somente-preparar]
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$RAIZ/backend"
FRONTEND="$RAIZ/frontend"
PORTA=""
NAVEGADOR=1
REINSTALAR=0
SOMENTE_PREPARAR=0

while [ $# -gt 0 ]; do
  case "$1" in
    --porta) PORTA="$2"; shift 2 ;;
    --sem-navegador) NAVEGADOR=0; shift ;;
    --reinstalar) REINSTALAR=1; shift ;;
    --somente-preparar) SOMENTE_PREPARAR=1; shift ;;
    *) echo "Opção desconhecida: $1" >&2; exit 2 ;;
  esac
done

etapa() { printf '\n==> %s\n' "$1"; }
parar() { printf '\nERRO: %s\n' "$1" >&2; exit 1; }
sha() { if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }

etapa "Procurando Python 3.11 ou mais novo"
PYTHON=""
for candidato in python3.14 python3.13 python3.12 python3.11 python3; do
  if command -v "$candidato" >/dev/null 2>&1 && "$candidato" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    PYTHON="$candidato"; break
  fi
done
[ -n "$PYTHON" ] || parar "Python 3.11+ não encontrado."
echo "    $("$PYTHON" --version) ($PYTHON)"

VENV="$BACKEND/.venv"
if [ "$REINSTALAR" = 1 ] && [ -d "$VENV" ]; then rm -rf "$VENV"; fi
if [ ! -x "$VENV/bin/python" ]; then
  etapa "Criando ambiente virtual em $VENV"
  "$PYTHON" -m venv "$VENV" || parar "Não foi possível criar o ambiente virtual (no Ubuntu/Debian: apt install python3-venv)."
fi
LOCK="$BACKEND/requirements.lock"
MARCA="$VENV/.alterlife-requirements.sha256"
if [ "$(cat "$MARCA" 2>/dev/null || true)" != "$(sha "$LOCK")" ]; then
  etapa "Instalando dependências do backend (versões e hashes travados)"
  "$VENV/bin/python" -m pip install --disable-pip-version-check --no-input --require-hashes -r "$LOCK"
  sha "$LOCK" > "$MARCA"
else
  echo "    Dependências do backend já instaladas."
fi

INDEX="$FRONTEND/dist/index.html"
PRECISA=0
if [ ! -f "$INDEX" ]; then
  PRECISA=1
elif [ -n "$(find "$FRONTEND/src" "$FRONTEND/public" "$FRONTEND/index.html" "$FRONTEND/package.json" "$FRONTEND/package-lock.json" "$FRONTEND/vite.config.ts" "$FRONTEND/tsconfig.json" -newer "$INDEX" -type f 2>/dev/null | head -1)" ]; then
  PRECISA=1
fi
if [ "$PRECISA" = 1 ]; then
  etapa "Compilando a interface (Node.js)"
  command -v node >/dev/null 2>&1 || parar "Node.js 22 LTS é necessário para compilar a interface."
  echo "    Node.js $(node --version)"
  MARCA_NPM="$FRONTEND/node_modules/.alterlife-package-lock.sha256"
  if [ "$(cat "$MARCA_NPM" 2>/dev/null || true)" != "$(sha "$FRONTEND/package-lock.json")" ]; then
    (cd "$FRONTEND" && npm ci --no-audit --no-fund)
    sha "$FRONTEND/package-lock.json" > "$MARCA_NPM"
  fi
  (cd "$FRONTEND" && npm run build)
else
  echo "    Interface já compilada e atualizada."
fi

if [ "$SOMENTE_PREPARAR" = 1 ]; then
  etapa "Pronto (--somente-preparar): ambiente e interface preparados; servidor não iniciado."
  exit 0
fi

etapa "Iniciando o AlterLife Studio"
ARGS=(-m alterlife)
[ -n "$PORTA" ] && ARGS+=(--port "$PORTA")
[ "$NAVEGADOR" = 1 ] && ARGS+=(--abrir-navegador)
export PYTHONPATH="$BACKEND/src"
exec "$VENV/bin/python" "${ARGS[@]}"
