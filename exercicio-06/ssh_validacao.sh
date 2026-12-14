#!/usr/bin/env bash
set -euo pipefail
CFG=/etc/ssh/sshd_config
BAK="$CFG.bak.$(date +%Y%m%d%H%M%S)"
KEY=/root/.ssh/id_ed25519_atlab
SSH_OPTS=(-i "$KEY" -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/root/.ssh/known_hosts_atlab -o BatchMode=yes)

section() { echo; echo "################ $* ################"; }
probe_auth_methods() {
    ssh -o BatchMode=yes -o PreferredAuthentications=none -o StrictHostKeyChecking=no \
        -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR atlab@127.0.0.1 true 2>&1 || true
}
reload_sshd() { kill -HUP "$(cat /run/sshd.pid)"; sleep 1; }

section "0. Preparacao (usuario e chave dedicados ao teste)"
id atlab >/dev/null 2>&1 || useradd -m -s /bin/bash atlab
install -d -m 700 /root/.ssh
[ -f "$KEY" ] || ssh-keygen -q -t ed25519 -N '' -C 'at-dr4' -f "$KEY"
install -d -m 700 -o atlab -g atlab /home/atlab/.ssh
install -m 600 -o atlab -g atlab "$KEY.pub" /home/atlab/.ssh/authorized_keys
echo "Chave publica autorizada: $(ssh-keygen -lf "$KEY.pub")"

section "1. Estado do servico SSH"
sshd -t && echo "sshd -t: sintaxe OK"
service ssh start
sleep 1
service ssh status
echo "PID (arquivo /run/sshd.pid): $(cat /run/sshd.pid)"
ps -o pid,ppid,user,etime,cmd -p "$(cat /run/sshd.pid)"

section "2. Porta em escuta e processo associado"
echo "\$ ss -tlnp 'sport = :22'"; ss -tlnp 'sport = :22'
echo "\$ lsof -nP -iTCP:22 -sTCP:LISTEN"; lsof -nP -iTCP:22 -sTCP:LISTEN
echo "\$ netstat -tlnp | grep ':22 '"; netstat -tlnp | grep ':22 '
echo "\$ banner do protocolo (/dev/tcp):"; timeout 2 bash -c 'exec 3<>/dev/tcp/127.0.0.1/22; head -n1 <&3' || true

section "3. Conexao remota controlada + comando remoto"
ssh "${SSH_OPTS[@]}" atlab@127.0.0.1 'echo "[remoto] user=$(id -un) uid=$(id -u) host=$(hostname) tty=${SSH_TTY:-none}"; echo "[remoto] SSH_CONNECTION=$SSH_CONNECTION"; uname -sr; date -Is'
echo "Exit code do ssh: $?"
echo "Sessao vista no servidor durante um comando remoto longo:"
ssh "${SSH_OPTS[@]}" atlab@127.0.0.1 'sleep 3' &
sleep 1.5
ss -tnp state established '( sport = :22 or dport = :22 )'
wait

section "4. Alteracao minima e reversivel: PasswordAuthentication no"
cp -p "$CFG" "$BAK"
echo "Backup: $BAK  (sha256 $(sha256sum "$BAK" | cut -c1-16))"
echo "[antes] sshd -T: $(sshd -T | grep -E '^passwordauthentication')"
echo "[antes] metodos anunciados: $(probe_auth_methods)"
sed -i 's/^#\?PasswordAuthentication .*/PasswordAuthentication no/' "$CFG"
echo "Diff aplicado:"; diff -u "$BAK" "$CFG" || true
if sshd -t; then
    echo "sshd -t: OK -> recarregando com SIGHUP (sessoes existentes preservadas)"
    reload_sshd
else
    echo "sshd -t FALHOU -> rollback imediato"; cp -p "$BAK" "$CFG"; exit 1
fi
echo "[depois] sshd -T: $(sshd -T | grep -E '^passwordauthentication')"
echo "[depois] metodos anunciados: $(probe_auth_methods)"
echo "[depois] acesso por chave continua funcionando:"
ssh "${SSH_OPTS[@]}" atlab@127.0.0.1 'echo "[remoto] ok $(id -un)@$(hostname)"'

section "5. Rollback"
cp -p "$BAK" "$CFG"
sshd -t && reload_sshd
echo "sha256 atual=$(sha256sum "$CFG" | cut -c1-16) backup=$(sha256sum "$BAK" | cut -c1-16)"
echo "[rollback] sshd -T: $(sshd -T | grep -E '^passwordauthentication')"
echo "[rollback] metodos anunciados: $(probe_auth_methods)"
ss -tlnp 'sport = :22'
