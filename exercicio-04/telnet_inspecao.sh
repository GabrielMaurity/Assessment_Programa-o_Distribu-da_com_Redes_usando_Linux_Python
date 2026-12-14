#!/usr/bin/env bash
set -uo pipefail
PORT=8080
cd "$(dirname "$0")"
python3 -m http.server "$PORT" --bind 127.0.0.1 --directory www > servidor_http.log 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null' EXIT
sleep 1

echo "### Servico autorizado: python3 http.server em 127.0.0.1:$PORT (PID $SRV)"
ss -tlnp "sport = :$PORT"
echo
echo "### Sessao telnet manual (stdin roteirizado para registro reproduzivel)"
{
  sleep 3
  printf 'GET /index.txt HTTP/1.1\nHost: 127.0.0.1\nUser-Agent: telnet-manual\n\n' | tee dados_enviados.txt
  sleep 2
} | telnet 127.0.0.1 "$PORT" > sessao_telnet.txt 2>&1 &
TEL=$!
sleep 1.5

echo "### Estado do host DURANTE a sessao (conexao aberta, antes do envio do request)"
echo "\$ ss -tnpo state established '( sport = :$PORT or dport = :$PORT )'"
ss -tnpo state established "( sport = :$PORT or dport = :$PORT )"
echo
echo "\$ netstat -tnp | grep :$PORT"
netstat -tnp 2>/dev/null | grep ":$PORT"
echo
echo "\$ lsof -nP -iTCP:$PORT"
lsof -nP -iTCP:"$PORT"
wait $TEL
echo
echo "### Dados enviados (cat -A; telnet converte \\n em CR LF no fio)"
cat -A dados_enviados.txt
echo
echo "### Transcricao da sessao telnet (resposta recebida)"
sed 's/\r$//' sessao_telnet.txt | sed 's/^/  | /'
echo
echo "### Estado APOS encerrar o telnet"
ss -tan "( sport = :$PORT or dport = :$PORT )"
echo
echo "### Log do servidor"
cat servidor_http.log
