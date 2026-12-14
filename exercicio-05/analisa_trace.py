import json
import re
import sys

import dns.resolver

HEADERS_PRINCIPAIS = ["host", "user-agent", "accept", "server", "content-type",
                      "content-length", "location", "date", "x-cache"]


def ler_trace(caminho):
    """Lê um arquivo do curl --trace-ascii e devolve uma lista de requisições."""
    requisicoes = []
    ip_atual = None
    secao = None

    for linha in open(caminho, encoding="utf-8", errors="replace"):
        linha = linha.rstrip("\n")

        conectado = re.search(r"Connected to \S+ \(([^)]+)\) port (\d+)", linha)
        if conectado:
            ip_atual = f"{conectado.group(1)}:{conectado.group(2)}"

        if "=> Send header" in linha:
            secao = "envio"
            continue
        if "<= Recv header" in linha:
            secao = "resposta"
            continue
        if "== Info" in linha or "SSL data" in linha or "Recv data" in linha:
            secao = None
            continue

        dado = re.match(r"^[0-9a-f]{4}: (.*)$", linha)
        if not dado or secao is None:
            continue
        texto = dado.group(1)

        pedido = re.match(r"^([A-Z]+) (\S+) HTTP/([\d.]+)$", texto)
        status = re.match(r"^HTTP/[\d.]+ (\d{3})", texto)
        header = re.match(r"^([A-Za-z0-9-]+): (.*)$", texto)

        if secao == "envio" and pedido:
            requisicoes.append({"metodo": pedido.group(1), "caminho": pedido.group(2),
                                "http": pedido.group(3), "ip_remoto": ip_atual,
                                "status": None, "headers": {}})
        elif secao == "resposta" and status and requisicoes:
            requisicoes[-1]["status"] = int(status.group(1))
        elif header and requisicoes:
            nome = header.group(1).lower()
            if nome in HEADERS_PRINCIPAIS:
                requisicoes[-1]["headers"][f"{secao}:{nome}"] = header.group(2)

    for req in requisicoes:
        req["host"] = req["headers"].get("envio:host")
    return requisicoes


def resolver_dns(dominio):
    resultado = {}
    for tipo in ["A", "AAAA"]:
        try:
            resposta = dns.resolver.resolve(dominio, tipo, lifetime=4)
            resultado[tipo] = sorted(r.to_text() for r in resposta)
        except dns.resolver.NoAnswer:
            resultado[tipo] = []
        except Exception as erro:
            resultado[tipo] = []
            print(f"  erro ao resolver {tipo}: {erro}")
    return resultado


def main():
    dominio = sys.argv[1]
    arquivos = sys.argv[2:]

    todas = {}
    for arquivo in arquivos:
        requisicoes = ler_trace(arquivo)
        todas[arquivo] = requisicoes
        print(f"===== {arquivo}: {len(requisicoes)} requisição(ões)")
        for i, req in enumerate(requisicoes, 1):
            print(f"  [{i}] {req['metodo']} {req['caminho']} HTTP/{req['http']}  host={req['host']}"
                  f"  status={req['status']}  ip_remoto={req['ip_remoto']}")
            for nome, valor in req["headers"].items():
                print(f"        {nome}: {valor[:70]}")

    print(f"\n===== DNS (dnspython) para {dominio}")
    dns_ips = resolver_dns(dominio)
    for tipo, ips in dns_ips.items():
        print(f"  {tipo}: {', '.join(ips) if ips else '(nenhum registro)'}")

    print("\n===== Comparação: IP usado pelo curl x IPs do DNS")
    ips_do_dns = dns_ips["A"] + dns_ips["AAAA"]
    for arquivo, requisicoes in todas.items():
        for req in requisicoes:
            ip = req["ip_remoto"].rsplit(":", 1)[0]
            resultado = "está no DNS" if ip in ips_do_dns else "NÃO está no DNS"
            print(f"  {arquivo}: {req['metodo']} {req['caminho']} -> {req['status']} via {req['ip_remoto']} ({resultado})")

    json.dump({"traces": todas, "dns": dns_ips}, open("resultado_ex5.json", "w"), indent=2, ensure_ascii=False)


main()
