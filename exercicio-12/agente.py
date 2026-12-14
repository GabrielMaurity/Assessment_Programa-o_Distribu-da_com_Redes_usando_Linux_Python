import ipaddress
import json
import os
import re
import socket
import subprocess
import threading
import time

import dns.resolver
from scapy.all import DNS, DNSQR, IP, UDP, sniff

HOST, PORTA = "127.0.0.1", 9500
TOKEN = os.environ.get("AGENT_TOKEN", "")
TIMEOUT = 5
TAMANHO_MAX_PEDIDO = 4096
MAX_PORTAS_VARREDURA = 1024
MAX_PEDIDOS = int(os.environ.get("MAX_PEDIDOS", "0"))  # 0 = sem limite


class PedidoInvalido(Exception):
    def __init__(self, codigo, detalhe):
        self.codigo = codigo
        self.detalhe = detalhe


def log(evento, **dados):
    print(json.dumps({"hora": time.strftime("%H:%M:%S"), "evento": evento, **dados}, ensure_ascii=False), flush=True)


# ---------- coletas ----------

def coletar_hostname():
    return socket.gethostname()


def coletar_enderecos():
    interfaces = json.loads(subprocess.run(["ip", "-j", "addr"], capture_output=True, text=True).stdout)
    enderecos = {"ipv4": [], "ipv6": []}
    for interface in interfaces:
        for end in interface["addr_info"]:
            tipo = "ipv4" if end["family"] == "inet" else "ipv6"
            enderecos[tipo].append(f"{interface['ifname']}: {end['local']}/{end['prefixlen']}")
    return enderecos


def coletar_rota_default():
    return subprocess.run(["ip", "route", "show", "default"], capture_output=True, text=True).stdout.strip()


def coletar_portas_em_escuta():
    saida = subprocess.run(["ss", "-tlnpH"], capture_output=True, text=True).stdout
    portas = []
    for linha in saida.splitlines():
        endereco, _, porta = linha.split()[3].rpartition(":")
        processo = re.search(r'\("([^"]+)",pid=(\d+)', linha)
        portas.append({"porta": int(porta), "bind": endereco,
                       "processo": f"{processo.group(1)}[{processo.group(2)}]" if processo else "desconhecido"})
    return sorted(portas, key=lambda p: p["porta"])


def testar_porta(porta, timeout=1.0):
    with socket.socket() as sock:
        sock.settimeout(timeout)
        return sock.connect_ex(("127.0.0.1", porta))


def coletar_testes_tcp(portas):
    return {porta: "aberta" if testar_porta(porta) == 0 else "fechada" for porta in portas}


def coletar_dns(nomes):
    resultado = {}
    for nome in nomes:
        resultado[nome] = {}
        for tipo in ["A", "AAAA"]:
            try:
                resposta = dns.resolver.resolve(nome, tipo, lifetime=3)
                resultado[nome][tipo] = sorted(r.to_text() for r in resposta)
            except dns.resolver.NoAnswer:
                resultado[nome][tipo] = []
            except Exception as erro:
                resultado[nome][tipo] = f"erro: {type(erro).__name__}"
    return resultado


def coletar_varredura(inicio, fim):
    abertas = [porta for porta in range(inicio, fim + 1) if testar_porta(porta, 0.3) == 0]
    return {"metodo": "connect_ex", "faixa": f"{inicio}-{fim}", "abertas": abertas}


def capturar_dns(segundos, resultado):
    """Roda em uma thread: captura o DNS que o próprio agente gera durante a coleta."""
    pacotes = sniff(iface="eth0", filter="udp port 53", timeout=segundos)
    consultas, respostas = [], []
    for p in pacotes:
        if DNS not in p or DNSQR not in p:
            continue
        nome = p[DNSQR].qname.decode()
        tipo = "A" if p[DNSQR].qtype == 1 else "AAAA" if p[DNSQR].qtype == 28 else p[DNSQR].qtype
        if p[DNS].qr == 0:
            consultas.append(f"{p[IP].src}:{p[UDP].sport} -> {p[IP].dst}:53 {nome} {tipo}")
        else:
            valores = [p[DNS].an[i].rdata for i in range(p[DNS].ancount)]
            valores = [v.decode() if isinstance(v, bytes) else str(v) for v in valores]
            respostas.append(f"{nome} {tipo}: {valores if valores else 'sem registros'}")
    resultado.update({"filtro": "udp port 53", "segundos": segundos, "pacotes": len(pacotes),
                      "consultas": consultas, "respostas": respostas})


# ---------- validação ----------

def eh_endereco_local(alvo):
    try:
        ipaddress.ip_address(alvo)
    except ValueError:
        return False
    locais = ["127.0.0.1"] + subprocess.run(["hostname", "-I"], capture_output=True, text=True).stdout.split()
    return alvo in locais


def validar(texto):
    try:
        pedido = json.loads(texto)
    except (ValueError, UnicodeDecodeError):
        raise PedidoInvalido("JSON_INVALIDO", "o pedido não é um JSON válido")
    if not isinstance(pedido, dict):
        raise PedidoInvalido("JSON_INVALIDO", "o pedido precisa ser um objeto JSON")
    if TOKEN and pedido.get("token") != TOKEN:
        raise PedidoInvalido("NAO_AUTORIZADO", "token ausente ou errado")
    if pedido.get("acao") != "diagnostico":
        raise PedidoInvalido("ACAO_INVALIDA", f"ação {pedido.get('acao')!r} não existe (use 'diagnostico')")

    portas = pedido.get("testes_tcp", [22, 80])
    if not isinstance(portas, list) or len(portas) > 20 or not all(isinstance(p, int) and 1 <= p <= 65535 for p in portas):
        raise PedidoInvalido("PARAMETRO_INVALIDO", "testes_tcp: lista de até 20 portas entre 1 e 65535")

    nomes = pedido.get("nomes_dns", ["pypi.org"])
    padrao_nome = r"^([a-zA-Z0-9-]{1,63}\.)+[a-zA-Z]{2,63}$"
    if not isinstance(nomes, list) or not 1 <= len(nomes) <= 5 or not all(isinstance(n, str) and re.match(padrao_nome, n) for n in nomes):
        raise PedidoInvalido("PARAMETRO_INVALIDO", "nomes_dns: de 1 a 5 nomes de domínio válidos")

    alvo = pedido.get("alvo_varredura", "127.0.0.1")
    if not eh_endereco_local(alvo):
        raise PedidoInvalido("FORA_DO_ESCOPO", f"só posso varrer o próprio host, recusei {alvo!r}")

    faixa = re.fullmatch(r"(\d+)-(\d+)", str(pedido.get("faixa_varredura", "1-1024")))
    if not faixa:
        raise PedidoInvalido("PARAMETRO_INVALIDO", "faixa_varredura deve ser 'inicio-fim'")
    inicio, fim = int(faixa.group(1)), int(faixa.group(2))
    if not 1 <= inicio <= fim <= 65535:
        raise PedidoInvalido("PARAMETRO_INVALIDO", "faixa_varredura fora de 1..65535")
    if fim - inicio + 1 > MAX_PORTAS_VARREDURA:
        raise PedidoInvalido("FORA_DO_ESCOPO", f"no máximo {MAX_PORTAS_VARREDURA} portas por varredura")

    segundos = pedido.get("segundos_captura", 3)
    if not isinstance(segundos, int) or not 0 <= segundos <= 5:
        raise PedidoInvalido("PARAMETRO_INVALIDO", "segundos_captura deve ser de 0 a 5")

    return {"testes_tcp": portas, "nomes_dns": nomes, "faixa": (inicio, fim), "segundos_captura": segundos}


# ---------- serviço ----------

def executar(funcao, *args):
    """Roda uma coleta. Se der erro, só aquela parte do relatório fica com erro."""
    try:
        return {"ok": True, "dados": funcao(*args)}
    except Exception as erro:
        return {"ok": False, "erro": f"{type(erro).__name__}: {erro}"}


def gerar_relatorio(parametros):
    captura = {}
    thread_captura = None
    if parametros["segundos_captura"]:
        thread_captura = threading.Thread(target=capturar_dns, args=(parametros["segundos_captura"], captura))
        thread_captura.start()
        time.sleep(0.3)

    relatorio = {
        "hostname": executar(coletar_hostname),
        "enderecos": executar(coletar_enderecos),
        "rota_default": executar(coletar_rota_default),
        "portas_em_escuta": executar(coletar_portas_em_escuta),
        "testes_tcp": executar(coletar_testes_tcp, parametros["testes_tcp"]),
        "dns": executar(coletar_dns, parametros["nomes_dns"]),
        "varredura": executar(coletar_varredura, *parametros["faixa"]),
    }
    if thread_captura:
        thread_captura.join()
        relatorio["captura_trafego"] = {"ok": True, "dados": captura}
    return relatorio


def ler_pedido(conn):
    dados = b""
    while b"\n" not in dados:
        pedaco = conn.recv(1024)
        if not pedaco:
            break
        dados += pedaco
        if len(dados) > TAMANHO_MAX_PEDIDO:
            raise PedidoInvalido("PEDIDO_GRANDE_DEMAIS", f"o pedido passou de {TAMANHO_MAX_PEDIDO} bytes")
    if not dados.strip():
        raise PedidoInvalido("PEDIDO_VAZIO", "a conexão fechou sem pedido")
    return dados.split(b"\n")[0]


def atender(conn, cliente):
    inicio = time.time()
    with conn:
        conn.settimeout(TIMEOUT)
        try:
            parametros = validar(ler_pedido(conn))
            resposta = {"status": "ok", "relatorio": gerar_relatorio(parametros)}
        except PedidoInvalido as erro:
            resposta = {"status": "erro", "codigo": erro.codigo, "detalhe": erro.detalhe}
        except socket.timeout:
            resposta = {"status": "erro", "codigo": "TIMEOUT", "detalhe": f"nenhum pedido completo em {TIMEOUT}s"}
        resposta["tempo_ms"] = round((time.time() - inicio) * 1000, 1)
        try:
            conn.sendall(json.dumps(resposta, ensure_ascii=False).encode() + b"\n")
        except OSError as erro:
            log("falha_ao_responder", cliente=cliente, erro=str(erro))
    log("pedido", cliente=f"{cliente[0]}:{cliente[1]}", status=resposta["status"],
        codigo=resposta.get("codigo"), tempo_ms=resposta["tempo_ms"])


def main():
    threads = []
    with socket.create_server((HOST, PORTA)) as servidor:
        log("escutando", endereco=f"{HOST}:{PORTA}", timeout=TIMEOUT)
        atendidos = 0
        while MAX_PEDIDOS == 0 or atendidos < MAX_PEDIDOS:
            conn, cliente = servidor.accept()
            atendidos += 1
            thread = threading.Thread(target=atender, args=(conn, cliente))
            thread.start()
            threads.append(thread)
        log("encerrando", atendidos=atendidos)
        for thread in threads:
            thread.join()
    log("socket_do_servidor_fechado")


main()
