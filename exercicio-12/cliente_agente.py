import argparse
import json
import socket
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--token", default="")
parser.add_argument("--acao", default="diagnostico")
parser.add_argument("--testes-tcp", type=int, nargs="*", default=[22, 8000, 8081, 9999])
parser.add_argument("--dns", nargs="+", default=["pypi.org", "files.pythonhosted.org"])
parser.add_argument("--alvo", default="127.0.0.1")
parser.add_argument("--faixa", default="1-1024")
parser.add_argument("--captura", type=int, default=3)
parser.add_argument("--bruto", help="manda este texto cru em vez do JSON montado")
parser.add_argument("-o", "--saida", required=True)
args = parser.parse_args()

if args.bruto is not None:
    pedido = args.bruto.encode() + b"\n"
else:
    pedido = json.dumps({"acao": args.acao, "token": args.token, "testes_tcp": args.testes_tcp,
                         "nomes_dns": args.dns, "alvo_varredura": args.alvo,
                         "faixa_varredura": args.faixa, "segundos_captura": args.captura}).encode() + b"\n"

try:
    with socket.create_connection(("127.0.0.1", 9500), timeout=30) as sock:
        sock.sendall(pedido)
        sock.shutdown(socket.SHUT_WR)
        resposta = b""
        while True:
            pedaco = sock.recv(65536)
            if not pedaco:
                break
            resposta += pedaco
    dados = json.loads(resposta)
except (OSError, ValueError) as erro:
    print(f"não consegui falar com o agente: {erro}")
    sys.exit(2)

with open(args.saida, "w") as arquivo:
    json.dump(dados, arquivo, indent=2, ensure_ascii=False)
print(f"status={dados['status']} codigo={dados.get('codigo', '-')} tempo={dados['tempo_ms']}ms -> {args.saida}")
