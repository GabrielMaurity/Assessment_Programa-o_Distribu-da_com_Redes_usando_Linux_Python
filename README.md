# Assessment — Programação Distribuída com Redes usando Linux e Python

Código dos 12 exercícios do AT. Cada exercício está na sua pasta, e os que têm mais de um programa (cliente, servidor, análise) estão em arquivos separados.

Tudo foi feito para rodar em **Linux, como root** (mexe em rotas, hostname, captura de pacotes etc.).

```bash
sudo apt install iproute2 net-tools telnet openssh-server nmap dnsutils dnsmasq-base isc-dhcp-client tcpdump lsof curl
pip install -r requirements.txt
```

| Pasta | Exercício | Como rodar |
|---|---|---|
| `exercicio-01` | Runbook de conectividade | `./runbook.sh` |
| `exercicio-02` | Alteração controlada de rotas | `./rota_controlada.sh` |
| `exercicio-03` | Hostname, /etc/hosts e DHCP | `./identidade.sh` e `./dhcp_lab.sh` |
| `exercicio-04` | Inspeção TCP com telnet | `./telnet_inspecao.sh` |
| `exercicio-05` | Trace HTTP + DNS em Python | `./gerar_traces.sh` |
| `exercicio-06` | Serviço SSH | `./ssh_validacao.sh` |
| `exercicio-07` | TCP com framing + scapy | `./executar_ex7.sh` (ou `servidor.py`, `cliente.py`, `analisa_trafego.py` separados) |
| `exercicio-08` | UDP com ACK | `./executar_ex8.sh` (ou `servidor_udp.py` e `cliente_udp.py`) |
| `exercicio-09` | Servidor HTTP com logs | `./executar_ex9.sh` |
| `exercicio-10` | Captura e análise de pacotes | `python3 captura_analise.py 16` e, em outro terminal, `./gerar_trafego.sh` |
| `exercicio-11` | Inventário de portas | `python3 inventario.py 127.0.0.1 <ip-da-maquina>` e `./correlacao_e_mitigacao.sh` |
| `exercicio-12` | Agente de diagnóstico | `./executar_ex12.sh` (ou `agente.py` e `cliente_agente.py`) |

Obs.: `exercicio-11/publico/config_backup.env` é um arquivo de teste com uma senha falsa, usado para mostrar a exposição do servidor HTTP.
