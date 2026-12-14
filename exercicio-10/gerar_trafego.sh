#!/usr/bin/env bash
sleep 1
for i in 1 2 3 4 5; do
    curl -s -o /dev/null -w "curl $i pypi.org -> %{http_code} %{remote_ip}\n" --max-time 5 https://pypi.org/simple/scapy/
    sleep 2
done &
for n in pypi.org files.pythonhosted.org pypi.org pypi.org; do dig +short +time=2 +tries=1 "$n" A | head -1; done
dig +time=2 +tries=1 nao-existe-at-dr4.invalid A | grep -E "status|QUESTION SECTION" -A1 | head -3
dig +time=2 +tries=1 host-inexistente.pypi.org A | grep status
curl -s -o /dev/null -w "files.pythonhosted.org -> %{http_code} %{remote_ip}\n" --max-time 5 http://files.pythonhosted.org/
wait
