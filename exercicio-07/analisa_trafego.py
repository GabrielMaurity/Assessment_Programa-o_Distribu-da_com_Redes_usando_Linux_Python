import json
import struct
import sys

from scapy.all import IP, TCP, rdpcap, sniff, wrpcap

PORTA = 9100


def capturar(segundos, arquivo):
    pacotes = sniff(iface="lo", filter=f"tcp port {PORTA}", timeout=segundos)
    wrpcap(arquivo, pacotes)
    print(f"captura: iface=lo filtro='tcp port {PORTA}' tempo={segundos}s pacotes={len(pacotes)}")


def separar_conexoes(pacotes):
    """Agrupa os bytes enviados pelo cliente em cada conexão (chave = porta do cliente)."""
    conexoes = {}
    for pacote in pacotes:
        if TCP not in pacote:
            continue
        tcp = pacote[TCP]
        if tcp.dport != PORTA:
            continue
        conexao = conexoes.setdefault(tcp.sport, {"segmentos": {}, "flags": []})
        conexao["flags"].append(str(tcp.flags))
        dados = bytes(tcp.payload)
        if dados:
            conexao["segmentos"][tcp.seq] = dados  # dict remove duplicatas do loopback
    return conexoes


def separar_respostas_rst(pacotes):
    portas_com_rst = set()
    for pacote in pacotes:
        if TCP in pacote and pacote[TCP].sport == PORTA and "R" in str(pacote[TCP].flags):
            portas_com_rst.add(pacote[TCP].dport)
    return portas_com_rst


def ler_mensagens(fluxo):
    """Aplica o framing (4 bytes de tamanho + corpo) sobre os bytes do fluxo."""
    mensagens = []
    posicao = 0
    while posicao + 4 <= len(fluxo):
        declarado = struct.unpack("!I", fluxo[posicao:posicao + 4])[0]
        corpo = fluxo[posicao + 4:posicao + 4 + declarado]
        mensagens.append((declarado, len(corpo)))
        posicao += 4 + len(corpo)
        if len(corpo) < declarado:
            break
    return mensagens


def ler_log_servidor(arquivo):
    eventos = {}
    portas = {}
    for linha in open(arquivo):
        registro = json.loads(linha)
        if registro["evento"] == "conexao_aberta":
            portas[registro["conexao"]] = int(registro["cliente"].split(":")[1])
        if registro["evento"] in ("mensagem_ok", "erro"):
            porta = portas[registro["conexao"]]
            eventos.setdefault(porta, []).append(registro)
    return eventos


def analisar(arquivo_pcap, arquivo_log):
    pacotes = rdpcap(arquivo_pcap)
    log = ler_log_servidor(arquivo_log)
    rst = separar_respostas_rst(pacotes)

    for porta, conexao in separar_conexoes(pacotes).items():
        segmentos = [conexao["segmentos"][seq] for seq in sorted(conexao["segmentos"])]
        fluxo = b"".join(segmentos)
        print(f"\n=== conexão do cliente na porta {porta}")
        print(f"  segmentos com dados: {len(segmentos)} (tamanhos: {[len(s) for s in segmentos]})")
        for i, (declarado, recebido) in enumerate(ler_mensagens(fluxo), 1):
            situacao = "ok" if declarado == recebido else "INCONSISTENTE"
            if declarado > 64 * 1024:
                situacao = "INCONSISTENTE (maior que o limite)"
            print(f"  mensagem {i}: declarado={declarado} recebido={recebido} -> {situacao}")
        for evento in log.get(porta, []):
            print(f"  log do servidor: {evento['evento']} seq={evento['seq']} "
                  f"declarado={evento['declarado']} recebido={evento['recebido']} {evento.get('codigo', '')}")
        if porta in rst:
            print("  obs: o servidor encerrou essa conexão com RST")


if sys.argv[1] == "capturar":
    capturar(int(sys.argv[2]), sys.argv[3])
else:
    analisar(sys.argv[2], sys.argv[3])
