import statistics
import sys
from collections import Counter

from scapy.all import DNS, DNSQR, IP, TCP, UDP, rdpcap, sniff, wrpcap

INTERFACE = "eth0"
FILTRO = "udp port 53 or tcp port 443 or tcp port 80"
TEMPO_MAXIMO = 120

# critérios objetivos
REPETICOES_DNS = 3            # mesmo nome consultado 3+ vezes = repetitivo
MIN_CONEXOES_PERIODICAS = 4   # 4+ conexões ao mesmo destino...
VARIACAO_MAXIMA = 0.25        # ...com intervalos quase iguais (desvio/média <= 0,25) = periódico
TIMEOUT_SYN = 1.0             # SYN sem SYN/ACK em 1 s = anômalo
CODIGOS_DNS = {0: "NOERROR", 2: "SERVFAIL", 3: "NXDOMAIN", 5: "REFUSED"}


def resumo(pacotes):
    print("== Resumo")
    print(f"  pacotes: {len(pacotes)}")
    print(f"  bytes: {sum(len(p) for p in pacotes)}")
    print(f"  duração: {float(pacotes[-1].time - pacotes[0].time):.1f}s")
    print(f"  protocolos: TCP={sum(1 for p in pacotes if TCP in p)} UDP={sum(1 for p in pacotes if UDP in p)}")


def pares(pacotes):
    print("\n== Pares mais relevantes (cliente -> serviço), por bytes")
    contagem = Counter()
    for p in pacotes:
        if IP not in p or not (TCP in p or UDP in p):
            continue
        camada = p[TCP] if TCP in p else p[UDP]
        if camada.dport in (53, 80, 443):
            par = (p[IP].src, f"{p[IP].dst}:{camada.dport}")
        else:
            par = (p[IP].dst, f"{p[IP].src}:{camada.sport}")
        contagem[par] += len(p)
    for (cliente, servico), total in contagem.most_common(6):
        print(f"  {cliente:<15} -> {servico:<22} {total} bytes")


def padroes(pacotes):
    print("\n== Padrões repetitivos")
    nomes = Counter(p[DNSQR].qname.decode() for p in pacotes if DNS in p and p[DNS].qr == 0 and DNSQR in p)
    for nome, vezes in nomes.items():
        if vezes >= REPETICOES_DNS:
            print(f"  DNS: {nome} consultado {vezes}x")

    horarios = {}
    for p in pacotes:
        if TCP in p and p[TCP].flags == "S":
            horarios.setdefault(f"{p[IP].dst}:{p[TCP].dport}", []).append(float(p.time))
    for destino, tempos in horarios.items():
        if len(tempos) < MIN_CONEXOES_PERIODICAS:
            continue
        intervalos = [b - a for a, b in zip(tempos, tempos[1:])]
        media = statistics.mean(intervalos)
        variacao = statistics.pstdev(intervalos) / media
        if variacao <= VARIACAO_MAXIMA:
            print(f"  conexões periódicas: {destino} {len(tempos)}x, a cada {media:.2f}s (variação {variacao:.3f})")


def anomalias(pacotes):
    print("\n== Anomalias")
    print("  critérios: resposta DNS com erro | conexão TCP com RST | SYN sem SYN/ACK em 1s")
    achados = []
    for p in pacotes:
        if DNS in p and p[DNS].qr == 1 and p[DNS].rcode != 0:
            codigo = CODIGOS_DNS.get(p[DNS].rcode, p[DNS].rcode)
            achados.append(f"DNS {codigo} para {p[DNSQR].qname.decode()}")
        if TCP in p and "R" in str(p[TCP].flags):
            achados.append(f"RST {p[IP].src}:{p[TCP].sport} -> {p[IP].dst}:{p[TCP].dport}")

    syn_ack = {}
    for p in pacotes:
        if TCP in p and p[TCP].flags == "SA":
            syn_ack[(p[IP].dst, p[TCP].dport)] = float(p.time)
    for p in pacotes:
        if TCP in p and p[TCP].flags == "S":
            resposta = syn_ack.get((p[IP].src, p[TCP].sport))
            if resposta is None or resposta - float(p.time) > TIMEOUT_SYN:
                achados.append(f"SYN sem resposta {p[IP].src}:{p[TCP].sport} -> {p[IP].dst}:{p[TCP].dport}")

    print(f"  encontradas: {len(achados)}")
    for achado in achados:
        print(f"    ! {achado}")


def main():
    if sys.argv[1] == "--arquivo":
        pacotes = rdpcap(sys.argv[2])
    else:
        segundos = int(sys.argv[1])
        if not 1 <= segundos <= TEMPO_MAXIMO:
            sys.exit(f"o tempo de captura precisa estar entre 1 e {TEMPO_MAXIMO}s")
        print(f"Capturando em {INTERFACE} por {segundos}s com o filtro '{FILTRO}'")
        pacotes = sniff(iface=INTERFACE, filter=FILTRO, timeout=segundos)
        wrpcap("captura_ex10.pcap", pacotes)

    resumo(pacotes)
    pares(pacotes)
    padroes(pacotes)
    anomalias(pacotes)


main()
