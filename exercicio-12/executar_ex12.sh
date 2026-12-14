#!/usr/bin/env bash
cd "$(dirname "$0")"
mkdir -p relatorios
export AGENT_TOKEN="token-de-laboratorio"
MAX_PEDIDOS=10 python3 agente.py > agente.log 2>&1 &
AGENTE=$!; sleep 1
echo "### Agente escutando"; ss -tlnp 'sport = :9500'

rodar() { echo; echo "\$ python3 cliente_agente.py $*"; python3 cliente_agente.py "$@"; }

echo; echo "### 1. Pedido válido"
rodar --token "$AGENT_TOKEN" -o relatorios/valido.json

echo; echo "### 2. Entradas inválidas"
rodar --token errado -o relatorios/token_errado.json
rodar --token "$AGENT_TOKEN" --acao "rm -rf /" -o relatorios/acao_invalida.json
rodar --token "$AGENT_TOKEN" --alvo 8.8.8.8 -o relatorios/alvo_externo.json
rodar --token "$AGENT_TOKEN" --faixa 1-65535 -o relatorios/faixa_grande.json
rodar --token "$AGENT_TOKEN" --dns 'pypi.org;id' -o relatorios/dns_invalido.json
rodar --token "$AGENT_TOKEN" --captura 60 -o relatorios/captura_longa.json
rodar --bruto '{"acao": "diagnostico", "token": ' -o relatorios/json_quebrado.json
echo; echo "\$ python3 cliente_agente.py --bruto \"AAAA...(5000 letras)\" -o relatorios/pedido_grande.json"
python3 cliente_agente.py --bruto "$(python3 -c 'print("A"*5000)')" -o relatorios/pedido_grande.json

echo; echo "### 3. Timeout: cliente conecta e não manda nada"
python3 -c "
import socket, time
s = socket.create_connection(('127.0.0.1', 9500)); t = time.time()
r = s.recv(4096); print(f'resposta depois de {time.time()-t:.1f}s: {r.decode().strip()}'); s.close()"
wait $AGENTE
echo; echo "### 4. Agente encerrado. Sockets que sobraram na porta 9500:"
ss -tanp '( sport = :9500 or dport = :9500 )'
echo; echo "### Log do agente"; cat agente.log
