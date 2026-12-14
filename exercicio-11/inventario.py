import re
import subprocess
import sys

import nmap

PORTAS_PERMITIDAS_PARA_FORA = [22]


def enderecos_do_host():
    saida = subprocess.run(["hostname", "-I"], capture_output=True, text=True).stdout
    return ["127.0.0.1"] + saida.split()


def varrer(alvo):
    if alvo not in enderecos_do_host():
        sys.exit(f"alvo {alvo} fora do escopo: só posso varrer o próprio host {enderecos_do_host()}")
    scanner = nmap.PortScanner()
    scanner.scan(hosts=alvo, ports="1-65535", arguments="-sT -sV --version-light -T4")
    portas = {}
    for porta, info in scanner[alvo].get("tcp", {}).items():
        servico = f"{info['name']} {info['product']} {info['version']}".strip()
        portas[porta] = (info["state"], servico)
    return portas


def portas_em_escuta():
    """Lê 'ss -tlnp' e devolve {porta: (endereço do bind, processo)}."""
    saida = subprocess.run(["ss", "-tlnpH"], capture_output=True, text=True).stdout
    resultado = {}
    for linha in saida.splitlines():
        endereco, _, porta = linha.split()[3].rpartition(":")
        processo = re.search(r'\("([^"]+)",pid=(\d+)', linha)
        dono = f"{processo.group(1)}[{processo.group(2)}]" if processo else "(sem processo visível)"
        resultado[int(porta)] = (endereco, dono)
    return resultado


def classificar(bind, porta, visivel_de_fora):
    if bind == "127.0.0.1":
        return "só local (ok)"
    if porta in PORTAS_PERMITIDAS_PARA_FORA:
        return "exposta de propósito"
    if visivel_de_fora:
        return "EXPOSIÇÃO EXCESSIVA"
    return "bind amplo, mas não visível"


def main():
    alvos = sys.argv[1:]
    resultados = {}
    for alvo in alvos:
        resultados[alvo] = varrer(alvo)
        print(f"== nmap -sT -sV -p 1-65535 {alvo}: {len(resultados[alvo])} porta(s) abertas")
        for porta, (estado, servico) in sorted(resultados[alvo].items()):
            print(f"   {porta:>5}/tcp {estado:<5} {servico}")

    escuta = portas_em_escuta()
    print("\n== Visão de fora (nmap) x visão de dentro (ss -tlnp)")
    print(f"   {'porta':>5}  {'bind':<10} {'processo':<24} {'visto em':<22} classificação")
    for porta in sorted(escuta):
        bind, dono = escuta[porta]
        visto_em = [alvo for alvo in alvos if porta in resultados[alvo]]
        visivel_de_fora = any(alvo != "127.0.0.1" for alvo in visto_em)
        print(f"   {porta:>5}  {bind:<10} {dono:<24} {','.join(visto_em):<22} "
              f"{classificar(bind, porta, visivel_de_fora)}")


main()
