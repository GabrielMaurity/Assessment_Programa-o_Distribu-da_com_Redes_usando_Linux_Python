import json
import socket
import struct
import time

SERVIDOR = ("127.0.0.1", 9100)


def montar_mensagem(objeto):
    corpo = json.dumps(objeto, ensure_ascii=False).encode()
    return struct.pack("!I", len(corpo)) + corpo


def ler_resposta(sock):
    cabecalho = sock.recv(4)
    if len(cabecalho) < 4:
        return None
    tamanho = struct.unpack("!I", cabecalho)[0]
    corpo = b""
    while len(corpo) < tamanho:
        pedaco = sock.recv(tamanho - len(corpo))
        if not pedaco:
            break
        corpo += pedaco
    return json.loads(corpo)


def conectar(nome):
    sock = socket.create_connection(SERVIDOR, timeout=5)
    print(f"\n[cenário {nome}] porta local {sock.getsockname()[1]}")
    return sock


def cenario_normal():
    with conectar("3 mensagens na mesma conexão") as sock:
        for i in range(1, 4):
            sock.sendall(montar_mensagem({"msg": f"mensagem {i}"}))
            print("  resposta:", ler_resposta(sock))


def cenario_grudadas():
    with conectar("3 mensagens num único send") as sock:
        tudo = montar_mensagem({"msg": "A"}) + montar_mensagem({"msg": "BB"}) + montar_mensagem({"msg": "CCC"})
        print(f"  enviando {len(tudo)} bytes de uma vez")
        sock.sendall(tudo)
        for _ in range(3):
            print("  resposta:", ler_resposta(sock))


def cenario_picotada():
    with conectar("1 mensagem em 3 pedaços") as sock:
        mensagem = montar_mensagem({"msg": "fragmentada em 3 pedaços"})
        for pedaco in [mensagem[:2], mensagem[2:15], mensagem[15:]]:
            print(f"  enviando pedaço de {len(pedaco)} bytes")
            sock.sendall(pedaco)
            time.sleep(0.3)
        print("  resposta:", ler_resposta(sock))


def cenario_json_invalido():
    with conectar("payload que não é JSON") as sock:
        corpo = b"\xff\xfe isso nao e json"
        sock.sendall(struct.pack("!I", len(corpo)) + corpo)
        print("  resposta:", ler_resposta(sock))
        sock.sendall(montar_mensagem({"msg": "a conexão continua funcionando"}))
        print("  resposta:", ler_resposta(sock))


def cenario_cortada():
    with conectar("declara 100 bytes, manda 40 e fecha o envio") as sock:
        sock.sendall(struct.pack("!I", 100) + b"x" * 40)
        sock.shutdown(socket.SHUT_WR)
        print("  resposta:", ler_resposta(sock))


def cenario_silencio():
    with conectar("declara 50 bytes, manda 20 e fica parado") as sock:
        sock.sendall(struct.pack("!I", 50) + b"y" * 20)
        print("  resposta:", ler_resposta(sock))


def cenario_grande_demais():
    with conectar("declara 1.000.000 bytes") as sock:
        sock.sendall(struct.pack("!I", 1_000_000) + b"z" * 10)
        print("  resposta:", ler_resposta(sock))


for cenario in [cenario_normal, cenario_grudadas, cenario_picotada, cenario_json_invalido,
                cenario_cortada, cenario_silencio, cenario_grande_demais]:
    cenario()
    time.sleep(0.2)
