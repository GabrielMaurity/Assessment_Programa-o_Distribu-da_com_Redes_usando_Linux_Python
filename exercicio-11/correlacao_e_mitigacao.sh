#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")"
echo "### Evidência interna das portas detectadas"
for p in 22 8000 2024; do
  echo "\$ ss -tlnp 'sport = :$p'"; ss -tlnp "sport = :$p"
  echo "\$ lsof -nP -iTCP:$p -sTCP:LISTEN"; lsof -nP -iTCP:$p -sTCP:LISTEN || echo "(lsof: nenhum processo do container detém este socket)"
  echo
done
echo "\$ netstat -tlnp | grep -E ':(22|8000|2024) '"; netstat -tlnp | grep -E ':(22|8000|2024) '
PID8000=$(ss -tlnpH 'sport = :8000' | grep -oP 'pid=\K\d+')
echo; echo "\$ ps -o pid,user,cmd -p $PID8000"; ps -o pid,user,cmd -p "$PID8000"
echo; echo "\$ ls -l /proc/$PID8000/cwd"; ls -l /proc/$PID8000/cwd

echo; echo "### Prova do risco: acesso pelo IP da interface externa (192.0.2.2)"
curl -s --noproxy '*' http://192.0.2.2:8000/ | grep -o 'href="[^"]*"'
echo "conteúdo obtido de /config_backup.env: $(curl -s --noproxy '*' http://192.0.2.2:8000/config_backup.env)"

echo; echo "### Mitigação: restringir bind a 127.0.0.1 e retirar o arquivo sensível do diretório servido"
kill "$PID8000"; sleep 0.5
mkdir -p quarentena && mv publico/config_backup.env quarentena/
nohup python3 -m http.server 8000 --bind 127.0.0.1 --directory publico > /tmp/http8000.log 2>&1 &
sleep 1
ss -tlnp 'sport = :8000'
echo "curl 192.0.2.2:8000 -> $(curl -s --noproxy '*' -o /dev/null -w '%{http_code} %{errormsg}' --max-time 3 http://192.0.2.2:8000/)"
echo "curl 127.0.0.1:8000 -> $(curl -s --noproxy '*' -o /dev/null -w '%{http_code}' --max-time 3 http://127.0.0.1:8000/)"
