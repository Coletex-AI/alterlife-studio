#!/usr/bin/env bash
# Prepara e inicia o Dramatika Studio em Linux/macOS (mesmas faixas de versão do scripts/start.ps1).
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

# Python 3.11 a 3.14: o pydantic-core do backend/requirements.lock ainda não tem wheel para o 3.15 (ver start.ps1).
etapa "Procurando Python 3.11 a 3.14"
PYTHON=""
NOVO_DEMAIS=""
for candidato in python3.14 python3.13 python3.12 python3.11 python3; do
  command -v "$candidato" >/dev/null 2>&1 || continue
  faixa="$("$candidato" -c 'import sys; v = sys.version_info[:2]; print("baixo" if v < (3, 11) else "alto" if v > (3, 14) else "ok")' 2>/dev/null || true)"
  if [ "$faixa" = ok ]; then PYTHON="$candidato"; break; fi
  if [ "$faixa" = alto ] && [ -z "$NOVO_DEMAIS" ]; then NOVO_DEMAIS="$("$candidato" --version 2>&1)"; fi
done
if [ -z "$PYTHON" ]; then
  [ -z "$NOVO_DEMAIS" ] || parar "Só encontrei o $NOVO_DEMAIS, mais novo do que as dependências travadas do estúdio aceitam (até 3.14). Instale também o Python 3.14; as duas versões podem conviver."
  parar "Python 3.11 a 3.14 não encontrado. Instale o Python 3.14."
fi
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
  command -v node >/dev/null 2>&1 || parar "Node.js 24 LTS (mínimo 22.13) é necessário para compilar a interface."
  # Faixas do frontend/package-lock.json: vite ^20.19 || >=22.12, jsdom ^22.13 || >=24, vitest ^22.12 || ^24.
  node -e 'const [a, b] = process.versions.node.split(".").map(Number); process.exit(a > 22 || (a === 22 && b >= 13) ? 0 : 1)' \
    || parar "Node.js $(node --version) é antigo para as dependências da interface; instale o 24 LTS (mínimo 22.13)."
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

etapa "Iniciando o Dramatika Studio"
ARGS=(-m alterlife)
[ -n "$PORTA" ] && ARGS+=(--port "$PORTA")
[ "$NAVEGADOR" = 1 ] && ARGS+=(--abrir-navegador)
export PYTHONPATH="$BACKEND/src"
exec "$VENV/bin/python" "${ARGS[@]}"
