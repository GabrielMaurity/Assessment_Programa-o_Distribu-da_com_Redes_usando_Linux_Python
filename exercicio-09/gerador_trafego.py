import json
import socket
import time

SERVIDOR = ("127.0.0.1", 8081)


def enviar(ip_origem, bruto):
    with socket.socket() as sock:
        sock.bind((ip_origem, 0))
        sock.connect(SERVIDOR)
        porta = sock.getsockname()[1]
        sock.sendall(bruto)
        resposta = b""
        while True:
            pedaco = sock.recv(4096)
            if not pedaco:
                break
            resposta += pedaco
    linha_pedido = bruto.split(b"\r\n")[0].decode()
    linha_status = resposta.split(b"\r\n")[0].decode()
    print(f"{ip_origem}:{porta:<6} {linha_pedido:<40} -> {linha_status}")


def pedido(metodo, caminho, corpo=None, tipo="application/json", com_host=True, extra=""):
    if isinstance(corpo, dict):
        corpo = json.dumps(corpo).encode()
    corpo = corpo or b""
    texto = f"{metodo} {caminho} HTTP/1.1\r\n"
    if com_host:
        texto += "Host: 127.0.0.1:8081\r\n"
    if corpo:
        texto += f"Content-Type: {tipo}\r\nContent-Length: {len(corpo)}\r\n"
    texto += extra + "\r\n"
    return texto.encode() + corpo


print("## cliente normal (127.0.0.10)")
for p in [pedido("GET", "/health"), pedido("POST", "/items", {"name": "sensor-a"}),
          pedido("POST", "/items", {"name": "sensor-b"}), pedido("GET", "/items"),
          pedido("GET", "/items/1"), pedido("DELETE", "/items/2"), pedido("GET", "/items/2"),
          pedido("HEAD", "/health"), pedido("GET", "/time"), pedido("GET", "/health"),
          pedido("GET", "/health"), pedido("POST", "/echo", {"ping": 1})]:
    enviar("127.0.0.10", p)
    time.sleep(0.05)

print("## cliente com requisições erradas (127.0.0.20)")
for p in [pedido("PUT", "/items", {"name": "x"}), pedido("BREW", "/health"), pedido("DELETE", "/health"),
          pedido("POST", "/items", b"name=x", "text/plain"), pedido("POST", "/items", {"nome": "sem name"}),
          pedido("POST", "/echo", b"{quebrado"), pedido("GET", "/health", com_host=False),
          b"LIXO SEM PROTOCOLO\r\n\r\n",
          pedido("POST", "/echo", extra="Content-Type: application/json\r\nContent-Length: 999999\r\n")]:
    enviar("127.0.0.20", p)
    time.sleep(0.05)

print("## varredura de caminhos (127.0.0.66)")
for caminho in ["/admin", "/.env", "/wp-login.php", "/phpmyadmin/", "/config.json",
                "/backup.zip", "/server-status", "/.git/config"]:
    enviar("127.0.0.66", pedido("GET", caminho))
