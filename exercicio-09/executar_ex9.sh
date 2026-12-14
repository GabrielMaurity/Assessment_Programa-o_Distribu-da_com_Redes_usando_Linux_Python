#!/usr/bin/env bash
cd "$(dirname "$0")"
rm -f access.jsonl
python3 captura_http.py capturar 12 captura_http.pcap > captura.txt &
CAPTURA=$!; sleep 2
python3 servidor_http.py access.jsonl &
SERVIDOR=$!; sleep 0.5
python3 gerador_trafego.py > respostas_cliente.txt
wait $CAPTURA
kill $SERVIDOR
python3 analisa_logs.py access.jsonl > analise_logs.txt
python3 captura_http.py comparar captura_http.pcap access.jsonl > correlacao_trafego_log.txt
cat captura.txt respostas_cliente.txt analise_logs.txt correlacao_trafego_log.txt
