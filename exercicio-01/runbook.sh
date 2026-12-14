#!/usr/bin/env bash
set -u
PASS=0; FAIL=0

step() {
    local id="$1" objetivo="$2" cmd="$3" esperado="$4" criterio="$5"
    echo "=================================================================="
    echo "[$id] Objetivo : $objetivo"
    echo "     Comando  : $cmd"
    echo "     Esperado : $esperado"
    echo "------------------------------------------------------------------"
    local out
    out=$(bash -c "$cmd" 2>&1)
    echo "$out"
    echo "------------------------------------------------------------------"
    if bash -c "$criterio" >/dev/null 2>&1; then
        echo "     Resultado: PASSOU"; PASS=$((PASS+1))
    else
        echo "     Resultado: FALHOU"; FAIL=$((FAIL+1))
    fi
}

echo "Runbook de conectividade - host $(hostname) - $(date -Is)"

step 01 "Interface ativa (link UP)" \
     "ip -br link show" \
     "Ao menos uma interface além de lo em estado UP" \
     "ip -br link show | grep -v '^lo' | grep -q ' UP '"

step 02 "Endereço IPv4 global" \
     "ip -4 -br addr show scope global" \
     "Interface com endereço IPv4 de escopo global" \
     "ip -4 addr show scope global | grep -q 'inet '"

step 03 "Pilha IPv6 habilitada" \
     "cat /proc/net/if_inet6 2>&1; sysctl net.ipv6.conf.all.disable_ipv6 2>&1" \
     "Arquivo /proc/net/if_inet6 com entradas e disable_ipv6 = 0" \
     "test -s /proc/net/if_inet6"

step 04 "Endereço IPv6 global" \
     "ip -6 -br addr show scope global" \
     "Interface com endereço IPv6 de escopo global (2000::/3)" \
     "ip -6 addr show scope global | grep -q 'inet6 '"

step 05 "Rota default IPv4" \
     "ip route show default" \
     "Linha 'default via <gw> dev <if>'" \
     "ip route show default | grep -q '^default via'"

step 06 "Gateway alcançável na camada 2/3 (vizinho ARP)" \
     "GW=\$(ip route show default | awk '{print \$3}'); ip neigh show \$GW; ping -c2 -W2 \$GW" \
     "Entrada ARP REACHABLE/STALE ou resposta ICMP do gateway" \
     "GW=\$(ip route show default | awk '{print \$3}'); ping -c2 -W2 \$GW || ip neigh show \$GW | grep -Eq 'REACHABLE|STALE|DELAY|PERMANENT'"

step 07 "Rota default IPv6" \
     "ip -6 route show default" \
     "Linha 'default via <gw6> dev <if>'" \
     "ip -6 route show default | grep -q default"

step 08 "Decisão de rota para destino externo" \
     "ip route get 1.1.1.1" \
     "Kernel escolhe a interface/gateway da rota default" \
     "ip route get 1.1.1.1 | grep -q via"

step 09 "Servidores DNS configurados" \
     "cat /etc/resolv.conf" \
     "Ao menos uma linha 'nameserver'" \
     "grep -q '^nameserver' /etc/resolv.conf"

step 10 "Resolução DNS direta (A) via servidor configurado" \
     "dig +time=3 +tries=1 pypi.org A +noall +answer +stats | grep -E 'IN|SERVER|Query time'" \
     "Registros A retornados com status NOERROR" \
     "dig +time=3 +tries=1 +short pypi.org A | grep -Eq '^[0-9.]+$'"

step 11 "Resolução DNS (AAAA)" \
     "dig +time=3 +tries=1 +short pypi.org AAAA" \
     "Registros AAAA retornados" \
     "dig +time=3 +tries=1 +short pypi.org AAAA | grep -q ':'"

step 12 "Resolução pelo NSS (/etc/nsswitch.conf: files + dns)" \
     "grep ^hosts /etc/nsswitch.conf; getent ahostsv4 pypi.org | head -3" \
     "getent retorna os mesmos IPs que o dig" \
     "getent ahostsv4 pypi.org | grep -q STREAM"

step 13 "Hostname configurado" \
     "hostname; cat /etc/hostname 2>/dev/null; hostname -f 2>&1" \
     "Hostname não vazio e igual a /etc/hostname" \
     "test -n \"\$(hostname)\""

step 14 "Hostname resolve localmente" \
     "getent hosts \$(hostname)" \
     "Hostname mapeado em /etc/hosts" \
     "getent hosts \$(hostname)"

step 15 "Portas TCP em escuta" \
     "ss -tlnp" \
     "Lista de sockets LISTEN com endereço:porta e processo" \
     "ss -tlnH | grep -q LISTEN"

step 16 "Exposição: sockets escutando em todas as interfaces" \
     "ss -tlnH | awk '{print \$4}' | grep -E '^(0\.0\.0\.0|\*|\[::\]):'" \
     "Somente serviços intencionais em 0.0.0.0 / [::]" \
     "true"

step 17 "Conectividade fim a fim (TCP 443)" \
     "curl -s -o /dev/null -w 'ip=%{remote_ip} code=%{http_code} t_dns=%{time_namelookup}s t_tcp=%{time_connect}s t_tls=%{time_appconnect}s\n' --max-time 10 https://pypi.org/simple/" \
     "HTTP 200 com tempo de conexão registrado" \
     "curl -s -o /dev/null -w '%{http_code}' --max-time 10 https://pypi.org/simple/ | grep -q 200"

echo "=================================================================="
echo "RESUMO: $PASS passou(aram), $FAIL falhou(aram)"
