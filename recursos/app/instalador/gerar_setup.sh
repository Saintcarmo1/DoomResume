#!/bin/sh
# Gera o DoomResume-Setup-<versão>.exe a partir do commit atual (precisa do git e do makensis:
# sudo apt install nsis). Uso: sh recursos/app/instalador/gerar_setup.sh [pasta de saída]
set -e
RAIZ=$(git rev-parse --show-toplevel)
DESTINO=${1:-$RAIZ/../doomresume-setup}
VERSAO=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$RAIZ/recursos/app/doomresume/__init__.py")
COMMIT=$(git -C "$RAIZ" rev-parse HEAD)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/arquivos" "$DESTINO"
git -C "$RAIZ" archive HEAD | tar -x -C "$TMP/arquivos"
# histórico junto: o botão Atualizar continua funcionando (git) sem precisar clonar
git -C "$RAIZ" bundle create "$TMP/doomresume.bundle" HEAD --tags 2>/dev/null
DESTINO=$(cd "$DESTINO" && pwd)
makensis -V2 -DVERSAO="$VERSAO" -DCOMMIT="$COMMIT" -DFONTE="$TMP" \
  -DSAIDA="$DESTINO/DoomResume-Setup-$VERSAO.exe" "$RAIZ/recursos/app/instalador/setup.nsi"
echo "Pronto: $DESTINO/DoomResume-Setup-$VERSAO.exe"
