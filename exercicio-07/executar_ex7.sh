#!/usr/bin/env bash
cd "$(dirname "$0")"
python3 analisa_trafego.py capturar 12 captura_ex7.pcap > captura.txt &
CAPTURA=$!
sleep 2
python3 servidor.py > servidor_ex7.log &
SERVIDOR=$!
sleep 0.5
python3 cliente.py > cliente_ex7.txt
wait $CAPTURA
kill $SERVIDOR
python3 analisa_trafego.py analisar captura_ex7.pcap servidor_ex7.log > analise_ex7.txt
cat captura.txt cliente_ex7.txt servidor_ex7.log analise_ex7.txt
