#!/usr/bin/env bash
set -euo pipefail
NEW_HOST="at-dr4-lab01"
ORIG_HOST=$(hostname)
HOSTS_BAK="/etc/hosts.bak.$(date +%s)"
OVERRIDE_NAME="pypi.org"
OVERRIDE_IP="127.0.0.42"

restore() {
    hostname "$ORIG_HOST"
    [ -f "$HOSTS_BAK" ] && cp -p "$HOSTS_BAK" /etc/hosts && rm -f "$HOSTS_BAK"
}
trap restore EXIT

echo "### PARTE A - Hostname temporario"
echo "[antes] hostname=$(hostname)  /etc/hostname=$(cat /etc/hostname)  uname -n=$(uname -n)"
echo "+ hostname $NEW_HOST   (runtime, nao altera /etc/hostname -> nao persiste a reboot)"
hostname "$NEW_HOST"
echo "[depois] hostname=$(hostname)  /etc/hostname=$(cat /etc/hostname)  uname -n=$(uname -n)"
echo "[depois] python socket.gethostname() = $(python3 -c 'import socket;print(socket.gethostname())')"
echo "[efeito] getent hosts $NEW_HOST -> '$(getent hosts "$NEW_HOST" || echo 'NAO RESOLVE')'"
echo "+ hostname $ORIG_HOST   (reversao)"
hostname "$ORIG_HOST"
echo "[revertido] hostname=$(hostname)"

echo
echo "### PARTE B - Override controlado em /etc/hosts"
cp -p /etc/hosts "$HOSTS_BAK"
echo "Backup: $HOSTS_BAK  sha256=$(sha256sum /etc/hosts | cut -c1-16)"
echo "[antes] getent hosts $OVERRIDE_NAME:"; getent hosts "$OVERRIDE_NAME"
echo "[antes] dig +short (consulta DNS direta, ignora /etc/hosts):"; dig +short +time=3 "$OVERRIDE_NAME" A
printf '%s\t%s\t# AT-DR4 override temporario\n' "$OVERRIDE_IP" "$OVERRIDE_NAME" >> /etc/hosts
echo "+ echo '$OVERRIDE_IP $OVERRIDE_NAME' >> /etc/hosts"
echo "[durante] /etc/hosts:"; cat /etc/hosts
echo "[durante] getent hosts $OVERRIDE_NAME  -> $(getent hosts "$OVERRIDE_NAME")"
echo "[durante] dig +short (DNS continua devolvendo IPs reais):"; dig +short +time=3 "$OVERRIDE_NAME" A
echo "[durante] curl usa NSS -> conecta no IP do override:"
curl -s -o /dev/null -w '  remote_ip=%{remote_ip} exit=%{exitcode} erro=%{errormsg}\n' --max-time 3 https://$OVERRIDE_NAME/ || true
cp -p "$HOSTS_BAK" /etc/hosts && rm -f "$HOSTS_BAK"
echo "+ restaurado a partir do backup"
echo "[depois] sha256=$(sha256sum /etc/hosts | cut -c1-16)"
echo "[depois] getent hosts $OVERRIDE_NAME:"; getent hosts "$OVERRIDE_NAME"
curl -s -o /dev/null -w '  remote_ip=%{remote_ip} code=%{http_code}\n' --max-time 5 https://$OVERRIDE_NAME/simple/
