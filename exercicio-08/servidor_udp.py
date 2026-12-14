import argparse
import json
import socket
import time

inicio = time.time()


def log(evento, texto):
    print(f"{time.strftime('%H:%M:%S')} +{time.time() - inicio:6.3f}s [servidor] {evento:<10} {texto}", flush=True)


def ler_perdas(texto):
    """'2:1,5:99' -> {2: 1, 5: 99}  (id: quantas vezes descartar)"""
    perdas = {}
    for item in texto.split(","):
        if item:
            id_msg, vezes = item.split(":")
            perdas[int(id_msg)] = int(vezes)
    return perdas


def deve_perder(perdas, id_msg):
    if perdas.get(id_msg, 0) > 0:
        perdas[id_msg] -= 1
        return True
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--porta", type=int, default=9200)
    parser.add_argument("--perder-dados", default="", help="simula perda do DATA. ex: 2:1,5:99")
    parser.add_argument("--perder-ack", default="", help="simula perda do ACK. ex: 3:1")
    args = parser.parse_args()

    perdas_dados = ler_perdas(args.perder_dados)
    perdas_ack = ler_perdas(args.perder_ack)
    ja_recebidas = set()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", args.porta))
    log("ESCUTANDO", f"127.0.0.1:{args.porta}")

    while True:
        dados, cliente = sock.recvfrom(2048)
        try:
            msg = json.loads(dados)
            id_msg, tentativa = msg["id"], msg["tentativa"]
        except (ValueError, KeyError):
            log("INVALIDA", f"{len(dados)} bytes de {cliente} ignorados")
            continue

        if deve_perder(perdas_dados, id_msg):
            log("PERDA_DADO", f"id={id_msg} tentativa={tentativa} (simulada)")
            continue

        if (cliente, id_msg) in ja_recebidas:
            log("DUPLICADA", f"id={id_msg} tentativa={tentativa} -> não processa de novo, só reenvia o ACK")
        else:
            ja_recebidas.add((cliente, id_msg))
            log("RECEBIDA", f"id={id_msg} tentativa={tentativa} texto={msg['texto']!r}")

        if deve_perder(perdas_ack, id_msg):
            log("PERDA_ACK", f"id={id_msg} (simulada)")
            continue

        sock.sendto(json.dumps({"tipo": "ACK", "id": id_msg, "tentativa": tentativa}).encode(), cliente)
        log("ACK_ENVIADO", f"id={id_msg} tentativa={tentativa}")


main()
