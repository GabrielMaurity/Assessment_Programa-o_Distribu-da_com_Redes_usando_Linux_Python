import argparse
import json
import socket
import time

inicio = time.time()


def log(evento, texto):
    print(f"{time.strftime('%H:%M:%S')} +{time.time() - inicio:6.3f}s [cliente]  {evento:<10} {texto}", flush=True)


def esperar_ack(sock, id_msg, prazo):
    """Espera o ACK do id até o prazo. Devolve o ACK ou None se der timeout."""
    while time.time() < prazo:
        sock.settimeout(prazo - time.time())
        try:
            dados, _ = sock.recvfrom(2048)
        except socket.timeout:
            return None
        ack = json.loads(dados)
        if ack["id"] == id_msg:
            return ack
        log("ACK_ATRASADO", f"id={ack['id']} tentativa={ack['tentativa']} (de uma mensagem já confirmada)")
    return None


def enviar_com_confirmacao(sock, servidor, id_msg, texto, timeout, max_retransmissoes):
    for tentativa in range(1, max_retransmissoes + 2):
        mensagem = {"tipo": "DATA", "id": id_msg, "tentativa": tentativa, "texto": texto}
        enviado_em = time.time()
        sock.sendto(json.dumps(mensagem).encode(), servidor)
        log("ENVIO" if tentativa == 1 else "REENVIO", f"id={id_msg} tentativa={tentativa}")

        ack = esperar_ack(sock, id_msg, enviado_em + timeout)
        if ack:
            tempo = (time.time() - enviado_em) * 1000
            log("ACK", f"id={id_msg} confirmou a tentativa {ack['tentativa']} ({tempo:.1f} ms)")
            return tentativa
        log("TIMEOUT", f"id={id_msg} tentativa={tentativa} sem ACK em {timeout}s")

    log("DESISTI", f"id={id_msg} depois de {max_retransmissoes + 1} tentativas")
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--porta", type=int, default=9200)
    parser.add_argument("--timeout", type=float, default=0.5)
    parser.add_argument("--retransmissoes", type=int, default=3)
    parser.add_argument("--primeiro-id", type=int, default=1)
    parser.add_argument("--intervalo", type=float, default=0.0)
    parser.add_argument("mensagens", nargs="+")
    args = parser.parse_args()

    servidor = ("127.0.0.1", args.porta)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    resumo = []
    for id_msg, texto in enumerate(args.mensagens, start=args.primeiro_id):
        tentativas = enviar_com_confirmacao(sock, servidor, id_msg, texto, args.timeout, args.retransmissoes)
        resumo.append((id_msg, tentativas))
        time.sleep(args.intervalo)
    sock.close()

    print("\nRESUMO:")
    for id_msg, tentativas in resumo:
        situacao = f"entregue na tentativa {tentativas}" if tentativas else "NÃO entregue"
        print(f"  id={id_msg}: {situacao}")


main()
