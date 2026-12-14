import json
import re
import socket
import sys
import threading
from datetime import datetime, timezone

HOST, PORTA = "127.0.0.1", 8081
LIMITE_CORPO = 16 * 1024
METODOS_CONHECIDOS = ["GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
FRASES = {200: "OK", 201: "Created", 204: "No Content", 400: "Bad Request", 404: "Not Found",
          405: "Method Not Allowed", 408: "Request Timeout", 413: "Content Too Large",
          415: "Unsupported Media Type", 422: "Unprocessable Content", 501: "Not Implemented"}

itens = {}
proximo_id = 1
trava = threading.Lock()
arquivo_log = open(sys.argv[1] if len(sys.argv) > 1 else "access.jsonl", "a")


class ErroHttp(Exception):
    def __init__(self, status, detalhe, headers=None):
        self.status = status
        self.detalhe = detalhe
        self.headers = headers or {}


# ---------- endpoints ----------

def get_health(req):
    return 200, {"status": "up"}


def get_time(req):
    return 200, {"utc": datetime.now(timezone.utc).isoformat()}


def get_items(req):
    return 200, {"items": list(itens.values())}


def post_items(req):
    global proximo_id
    dados = ler_json(req)
    nome = dados.get("name")
    if not isinstance(nome, str) or not 1 <= len(nome) <= 64:
        raise ErroHttp(422, "o campo 'name' é obrigatório (texto de 1 a 64 caracteres)")
    with trava:
        item = {"id": proximo_id, "name": nome}
        itens[proximo_id] = item
        proximo_id += 1
    return 201, item


def get_item(req, id_item):
    if id_item not in itens:
        raise ErroHttp(404, f"item {id_item} não existe")
    return 200, itens[id_item]


def delete_item(req, id_item):
    if itens.pop(id_item, None) is None:
        raise ErroHttp(404, f"item {id_item} não existe")
    return 204, None


def post_echo(req):
    return 200, {"recebido": ler_json(req)}


ROTAS = {
    r"/health": {"GET": get_health},
    r"/time": {"GET": get_time},
    r"/items": {"GET": get_items, "POST": post_items},
    r"/items/(\d+)": {"GET": get_item, "DELETE": delete_item},
    r"/echo": {"POST": post_echo},
}


# ---------- protocolo ----------

def ler_json(req):
    if "application/json" not in req["headers"].get("content-type", ""):
        raise ErroHttp(415, "Content-Type precisa ser application/json")
    try:
        dados = json.loads(req["corpo"])
    except (ValueError, UnicodeDecodeError):
        raise ErroHttp(400, "o corpo não é um JSON válido")
    if not isinstance(dados, dict):
        raise ErroHttp(400, "o corpo precisa ser um objeto JSON")
    return dados


def ler_requisicao(conn, req):
    dados = b""
    while b"\r\n\r\n" not in dados:
        pedaco = conn.recv(4096)
        if not pedaco:
            raise ErroHttp(400, "conexão fechou antes do fim dos headers")
        dados += pedaco
        if len(dados) > 8192:
            raise ErroHttp(400, "headers grandes demais")

    cabeca, _, resto = dados.partition(b"\r\n\r\n")
    linhas = cabeca.decode("latin-1").split("\r\n")

    primeira = re.match(r"^([A-Z]+) (/\S*) HTTP/(1\.[01])$", linhas[0])
    if not primeira:
        raise ErroHttp(400, f"linha de requisição inválida: {linhas[0][:40]!r}")
    req["metodo"], req["caminho"], versao = primeira.groups()

    for linha in linhas[1:]:
        nome, separador, valor = linha.partition(":")
        if not separador:
            raise ErroHttp(400, f"header malformado: {linha[:40]!r}")
        req["headers"][nome.strip().lower()] = valor.strip()

    if versao == "1.1" and "host" not in req["headers"]:
        raise ErroHttp(400, "HTTP/1.1 exige o header Host")

    tamanho = req["headers"].get("content-length", "0")
    if not tamanho.isdigit():
        raise ErroHttp(400, "Content-Length inválido")
    if int(tamanho) > LIMITE_CORPO:
        raise ErroHttp(413, f"corpo maior que {LIMITE_CORPO} bytes")
    corpo = resto
    while len(corpo) < int(tamanho):
        pedaco = conn.recv(4096)
        if not pedaco:
            raise ErroHttp(400, "corpo incompleto")
        corpo += pedaco
    req["corpo"] = corpo[:int(tamanho)]


def rotear(req):
    if req["metodo"] not in METODOS_CONHECIDOS:
        raise ErroHttp(501, f"método {req['metodo']} não implementado")
    for padrao, metodos in ROTAS.items():
        encontrou = re.fullmatch(padrao, req["caminho"])
        if not encontrou:
            continue
        metodo = "GET" if req["metodo"] == "HEAD" else req["metodo"]
        if metodo not in metodos:
            permitidos = ", ".join(metodos)
            raise ErroHttp(405, f"{req['metodo']} não é aceito em {req['caminho']}", {"Allow": permitidos})
        parametros = [int(p) for p in encontrou.groups()]
        return metodos[metodo](req, *parametros)
    raise ErroHttp(404, f"{req['caminho']} não encontrado")


def montar_resposta(status, corpo, headers_extras, so_cabecalho):
    conteudo = b"" if corpo is None else json.dumps(corpo, ensure_ascii=False).encode()
    headers = {"Server": "at-dr4-socket", "Connection": "close", "Content-Length": str(len(conteudo))}
    if conteudo:
        headers["Content-Type"] = "application/json; charset=utf-8"
    headers.update(headers_extras)
    texto = f"HTTP/1.1 {status} {FRASES[status]}\r\n"
    texto += "".join(f"{nome}: {valor}\r\n" for nome, valor in headers.items()) + "\r\n"
    return texto.encode() + (b"" if so_cabecalho else conteudo)


def registrar(ip, porta, req, status, tamanho):
    registro = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "ip": ip, "porta": porta, "metodo": req["metodo"], "endpoint": req["caminho"],
                "status": status, "bytes": tamanho}
    with trava:
        arquivo_log.write(json.dumps(registro) + "\n")
        arquivo_log.flush()


def atender(conn, endereco):
    req = {"metodo": "-", "caminho": "-", "headers": {}, "corpo": b""}
    headers_extras = {}
    conn.settimeout(5)
    try:
        ler_requisicao(conn, req)
        status, corpo = rotear(req)
    except ErroHttp as erro:
        status, corpo, headers_extras = erro.status, {"erro": FRASES[erro.status], "detalhe": erro.detalhe}, erro.headers
    except socket.timeout:
        status, corpo = 408, {"erro": "Request Timeout"}

    resposta = montar_resposta(status, corpo, headers_extras, req["metodo"] == "HEAD")
    try:
        conn.sendall(resposta)
    except OSError:
        pass
    conn.close()
    registrar(endereco[0], endereco[1], req, status, len(resposta))


def main():
    servidor = socket.create_server((HOST, PORTA))
    print(f"servidor HTTP em http://{HOST}:{PORTA}", flush=True)
    while True:
        conn, endereco = servidor.accept()
        threading.Thread(target=atender, args=(conn, endereco), daemon=True).start()


main()
