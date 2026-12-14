import json
import socket
import struct
import threading
from datetime import datetime

HOST, PORTA = "127.0.0.1", 9100
TAMANHO_MAXIMO = 64 * 1024
TIMEOUT = 2.0


def log(evento, **dados):
    registro = {"hora": datetime.now().strftime("%H:%M:%S.%f")[:-3], "evento": evento, **dados}
    print(json.dumps(registro, ensure_ascii=False), flush=True)


def receber_exato(conn, quantidade):
    """Lê exatamente 'quantidade' bytes. Devolve menos se a conexão fechar ou der timeout."""
    dados = b""
    while len(dados) < quantidade:
        try:
            pedaco = conn.recv(quantidade - len(dados))
        except socket.timeout:
            break
        if not pedaco:
            break
        dados += pedaco
    return dados


def enviar_mensagem(conn, objeto):
    corpo = json.dumps(objeto, ensure_ascii=False).encode()
    conn.sendall(struct.pack("!I", len(corpo)) + corpo)


def enviar_erro(conn, conexao, seq, codigo, declarado, recebido, detalhe):
    log("erro", conexao=conexao, seq=seq, codigo=codigo, declarado=declarado, recebido=recebido)
    enviar_mensagem(conn, {"status": "erro", "seq": seq, "codigo": codigo,
                           "declarado": declarado, "recebido": recebido, "detalhe": detalhe})


def atender(conn, endereco, conexao):
    log("conexao_aberta", conexao=conexao, cliente=f"{endereco[0]}:{endereco[1]}")
    conn.settimeout(TIMEOUT)
    seq = 0
    try:
        while True:
            seq += 1
            cabecalho = receber_exato(conn, 4)
            if len(cabecalho) == 0:
                log("sem_mais_mensagens", conexao=conexao, total=seq - 1)
                break
            if len(cabecalho) < 4:
                enviar_erro(conn, conexao, seq, "CABECALHO_INCOMPLETO", 4, len(cabecalho), "cabeçalho cortado")
                break

            declarado = struct.unpack("!I", cabecalho)[0]
            if declarado > TAMANHO_MAXIMO:
                enviar_erro(conn, conexao, seq, "MENSAGEM_GRANDE_DEMAIS", declarado, 0,
                            f"o limite é {TAMANHO_MAXIMO} bytes")
                break

            corpo = receber_exato(conn, declarado)
            if len(corpo) < declarado:
                enviar_erro(conn, conexao, seq, "TAMANHO_DIFERENTE", declarado, len(corpo),
                            "o corpo chegou incompleto (conexão fechou ou deu timeout)")
                break

            try:
                mensagem = json.loads(corpo.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                enviar_erro(conn, conexao, seq, "PAYLOAD_INVALIDO", declarado, len(corpo), "não é JSON UTF-8")
                continue

            log("mensagem_ok", conexao=conexao, seq=seq, declarado=declarado, recebido=len(corpo))
            enviar_mensagem(conn, {"status": "ok", "seq": seq, "recebido": len(corpo), "eco": mensagem})
    finally:
        conn.close()
        log("conexao_fechada", conexao=conexao)


def main():
    servidor = socket.create_server((HOST, PORTA))
    log("escutando", endereco=f"{HOST}:{PORTA}")
    conexao = 0
    while True:
        conn, endereco = servidor.accept()
        conexao += 1
        threading.Thread(target=atender, args=(conn, endereco, conexao), daemon=True).start()


main()
