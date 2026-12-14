#!/usr/bin/env bash
set -uo pipefail
NS=dhcplab
WORK=/tmp/dhcplab; mkdir -p "$WORK"

cleanup() {
    pkill -f "dnsmasq.*$WORK" 2>/dev/null; pkill -f "dhclient.*$WORK" 2>/dev/null
    ip netns del "$NS" 2>/dev/null; ip link del vlab0 2>/dev/null; rm -rf "/etc/netns/$NS"
}
trap cleanup EXIT
cleanup

echo "### Contexto: o host usa configuracao estatica injetada pelo hipervisor"
echo "\$ ls -la /var/lib/dhcp/"; ls -la /var/lib/dhcp/
echo "\$ ps -ef | grep -E 'dhclient|dhcpcd|systemd-networkd|NetworkManager' | grep -v grep"
ps -ef | grep -E 'dhclient|dhcpcd|systemd-networkd|NetworkManager' | grep -v grep || echo "(nenhum cliente DHCP em execucao)"
echo "-> Sem lease no host. Para coletar evidencia real de DHCP, montamos um laboratorio isolado:"
echo "   netns '$NS' (cliente dhclient) <-- veth --> vlab0 10.99.0.1 (servidor dnsmasq)"

ip netns add "$NS"
ip link add vlab0 type veth peer name vlab1
ip link set vlab1 netns "$NS"
ip addr add 10.99.0.1/24 dev vlab0; ip link set vlab0 up
ip netns exec "$NS" ip link set lo up; ip netns exec "$NS" ip link set vlab1 up
mkdir -p "/etc/netns/$NS"; : > "/etc/netns/$NS/resolv.conf"

run_scenario() {
    local name="$1"; shift
    echo; echo "=================== CENARIO: $name ==================="
    : > "/etc/netns/$NS/resolv.conf"
    ip netns exec "$NS" ip addr flush dev vlab1
    ip netns exec "$NS" ip route flush table main
    dnsmasq --conf-file=/dev/null --pid-file="$WORK/dnsmasq.pid" --interface=vlab0 --bind-interfaces \
        --dhcp-range=10.99.0.50,10.99.0.60,255.255.255.0,10m \
        --dhcp-leasefile="$WORK/server.leases" --log-dhcp --log-facility="$WORK/dnsmasq_$name.log" "$@"
    sleep 1
    timeout 20 ip netns exec "$NS" dhclient -v -1 -pf "$WORK/dhclient.pid" -lf "$WORK/client_$name.leases" vlab1 2>&1 | grep -E 'DHCP|bound'
    echo "--- Arquivo de lease do cliente ($WORK/client_$name.leases)"; cat "$WORK/client_$name.leases"
    echo "--- Log do servidor (opcoes enviadas)"; grep -E 'sent size|DHCPACK|DHCPOFFER' "$WORK/dnsmasq_$name.log"
    echo "--- Estado de rede do cliente"
    ip netns exec "$NS" ip -4 -br addr show vlab1
    echo "\$ ip route"; ip netns exec "$NS" ip route
    echo "\$ cat /etc/resolv.conf (visao do cliente)"; ip netns exec "$NS" cat /etc/resolv.conf
    echo "--- Impacto operacional"
    echo "\$ ping -c1 -W1 10.99.0.1 (mesma sub-rede)"; ip netns exec "$NS" ping -c1 -W1 10.99.0.1 | grep -E 'received|unreachable'
    echo "\$ ip route get 8.8.8.8 (fora da sub-rede)"; ip netns exec "$NS" ip route get 8.8.8.8 2>&1
    echo "\$ getent hosts gw.lab.local (DNS)"; timeout 5 ip netns exec "$NS" getent hosts gw.lab.local || echo "falhou: exit=$?"
    ip netns exec "$NS" dhclient -r -pf "$WORK/dhclient.pid" -lf "$WORK/client_$name.leases" vlab1 2>/dev/null
    kill "$(cat "$WORK/dnsmasq.pid")"; sleep 0.5
}

DNSOPTS=(--port=53 --listen-address=10.99.0.1 --no-resolv --address=/gw.lab.local/10.99.0.1)
run_scenario completo \
    --dhcp-option=option:router,10.99.0.1 --dhcp-option=option:dns-server,10.99.0.1 \
    --dhcp-option=option:domain-name,lab.local --dhcp-option=option:ntp-server,10.99.0.1 \
    --dhcp-option=option:mtu,1400 "${DNSOPTS[@]}"

run_scenario sem_gw_dns \
    --dhcp-option=option:router --dhcp-option=option:dns-server "${DNSOPTS[@]}"

cp "$WORK"/client_*.leases "$WORK"/dnsmasq_*.log . 2>/dev/null
