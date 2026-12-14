import json
import sys

from scapy.all import TCP, IP, rdpcap, sniff, wrpcap

PORTA = 8081


def capturar(segundos, arquivo):
    pacotes = sniff(iface="lo", filter=f"tcp port {PORTA}", timeout=segundos)
    wrpcap(arquivo, pacotes)
    print(f"captura: filtro='tcp port {PORTA}' tempo={segundos}s pacotes={len(pacotes)}")


def remontar_conexoes(pacotes):
    """Para cada conexão (ip:porta do cliente), junta os bytes do pedido e da resposta."""
    conexoes = {}
    for pacote in pacotes:
        if TCP not in pacote or not bytes(pacote[TCP].payload):
            continue
        ip, tcp = pacote[IP], pacote[TCP]
        if tcp.dport == PORTA:
            cliente, lado = f"{ip.src}:{tcp.sport}", "pedido"
        else:
            cliente, lado = f"{ip.dst}:{tcp.dport}", "resposta"
        conexao = conexoes.setdefault(cliente, {"pedido": {}, "resposta": {}})
        conexao[lado][tcp.seq] = bytes(tcp.payload)

    resultado = {}
    for cliente, partes in conexoes.items():
        pedido = b"".join(partes["pedido"][s] for s in sorted(partes["pedido"]))
        resposta = b"".join(partes["resposta"][s] for s in sorted(partes["resposta"]))
        primeira_linha = pedido.split(b"\r\n")[0].decode(errors="replace").split(" ")
        if len(primeira_linha) == 3 and primeira_linha[2].startswith("HTTP/"):
            metodo, caminho = primeira_linha[0], primeira_linha[1]
        else:
            metodo, caminho = "-", "-"
        status = int(resposta[9:12]) if resposta.startswith(b"HTTP/1.1") else None
        resultado[cliente] = (metodo, caminho, status, len(resposta))
    return resultado


def comparar(arquivo_pcap, arquivo_log):
    no_fio = remontar_conexoes(rdpcap(arquivo_pcap))
    no_log = {}
    for linha in open(arquivo_log):
        r = json.loads(linha)
        no_log[f"{r['ip']}:{r['porta']}"] = (r["metodo"], r["endpoint"], r["status"], r["bytes"])

    iguais = 0
    print(f"Conexões remontadas a partir do pcap: {len(no_fio)}")
    for cliente in sorted(no_fio):
        fio, log = no_fio[cliente], no_log.get(cliente)
        igual = fio == log
        iguais += igual
        print(f"  {cliente:<17} fio: {fio[0]:<6} {fio[1]:<14} {fio[2]} {fio[3]:>3}B | "
              f"log: {log[0]:<6} {log[1]:<14} {log[2]} {log[3]:>3}B  {'OK' if igual else 'DIFERENTE'}")
    print(f"\nResultado: {iguais}/{len(no_fio)} conexões idênticas entre o tráfego e o log")


if sys.argv[1] == "capturar":
    capturar(int(sys.argv[2]), sys.argv[3])
else:
    comparar(sys.argv[2], sys.argv[3])
