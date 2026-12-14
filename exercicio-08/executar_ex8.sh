#!/usr/bin/env bash
cd "$(dirname "$0")"
echo "########## CENÁRIO A: perdas simuladas (id2: DATA perdido 1x | id3: ACK perdido 1x | id5: DATA perdido sempre)"
python3 servidor_udp.py --porta 9200 --perder-dados 2:1,5:99 --perder-ack 3:1 > servidor_A.log &
SERVIDOR=$!; sleep 0.5
python3 cliente_udp.py --porta 9200 --timeout 0.5 --retransmissoes 3 msg-1 msg-2 msg-3 msg-4 msg-5 > cliente_A.log
kill $SERVIDOR
echo "--- cliente"; cat cliente_A.log; echo "--- servidor"; cat servidor_A.log

echo
echo "########## CENÁRIO B: servidor congelado com SIGSTOP por 1,3 s (atraso de verdade, sem simulação)"
python3 servidor_udp.py --porta 9201 > servidor_B.log &
SERVIDOR=$!; sleep 0.5
( sleep 0.3; kill -STOP $SERVIDOR; echo "$(date +%H:%M:%S) SIGSTOP no servidor (pid $SERVIDOR)"
  sleep 1.3; kill -CONT $SERVIDOR; echo "$(date +%H:%M:%S) SIGCONT no servidor" ) > congelamento_B.log &
python3 cliente_udp.py --porta 9201 --timeout 0.4 --retransmissoes 4 --primeiro-id 10 --intervalo 0.25 b-10 b-11 b-12 b-13 > cliente_B.log
sleep 0.5; kill $SERVIDOR
echo "--- congelamento"; cat congelamento_B.log
echo "--- cliente"; cat cliente_B.log; echo "--- servidor"; cat servidor_B.log
