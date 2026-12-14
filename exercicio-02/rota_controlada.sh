#!/usr/bin/env bash
set -euo pipefail
DEST="198.51.100.10/32"
GW=$(ip route show default | awk '{print $3; exit}')
DEV=$(ip route show default | awk '{print $5; exit}')

rollback() { ip route del "$DEST" 2>/dev/null && echo "[rollback] rota $DEST removida" || true; }
trap rollback ERR INT

echo "### 1. Estado inicial ($(date -Is))"
ip route show | tee antes.txt
echo
echo "Rota default : $(ip route show default)"
echo "Interface    : $DEV"
echo "Rotas especificas (nao-default):"
ip route show | grep -v '^default' | sed 's/^/  /'
echo
echo "### 2. Decisao do kernel para $DEST ANTES da alteracao"
ip route get "${DEST%/*}"

echo
echo "### 3. Adicionando rota host /32 (escopo restrito) do tipo unreachable"
echo "+ ip route add unreachable $DEST metric 50"
ip route add unreachable "$DEST" metric 50
ip route show | tee durante.txt
echo
echo "Diff antes -> durante:"
diff antes.txt durante.txt || true
echo
echo "Decisao do kernel para $DEST com a nova rota (longest prefix match):"
ip route get "${DEST%/*}" 2>&1 || true
echo "Destino fora da rota (198.51.100.11) continua usando default:"
ip route get 198.51.100.11

echo
echo "### 4. Rollback"
echo "+ ip route del $DEST"
ip route del "$DEST"
ip route show | tee depois.txt
echo
if diff -q antes.txt depois.txt >/dev/null; then
    echo "VERIFICACAO: tabela final IDENTICA a inicial (sha256 $(sha256sum depois.txt | cut -c1-16))"
else
    echo "VERIFICACAO: divergencia detectada"; diff antes.txt depois.txt; exit 1
fi
