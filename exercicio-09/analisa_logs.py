import json
import re
import sys
from collections import Counter
from datetime import datetime

ERROS_PARA_ALERTA = 5
JANELA_SEGUNDOS = 10

registros = [json.loads(linha) for linha in open(sys.argv[1])]
print(f"Total de requisições: {len(registros)}")
print(f"Status: {dict(sorted(Counter(r['status'] for r in registros).items()))}")

print("\nEndpoints mais acessados:")
endpoints = Counter(re.sub(r"/\d+$", "/{id}", r["endpoint"]) for r in registros)
for endpoint, quantidade in endpoints.most_common(5):
    print(f"  {quantidade:3}x {endpoint}")

print("\nMétodos inválidos (405 = método não aceito no endpoint, 501 = método desconhecido):")
for r in registros:
    if r["status"] in (405, 501):
        print(f"  {r['timestamp']}  {r['ip']:<11} {r['metodo']:<7} {r['endpoint']:<8} -> {r['status']}")

print(f"\nPadrão anômalo: um IP com {ERROS_PARA_ALERTA} ou mais erros 4xx em {JANELA_SEGUNDOS}s (cara de varredura)")
erros_por_ip = {}
for r in registros:
    if 400 <= r["status"] < 500:
        hora = datetime.fromisoformat(r["timestamp"])
        erros_por_ip.setdefault(r["ip"], []).append((hora, r["endpoint"]))

for ip, erros in erros_por_ip.items():
    for i in range(len(erros)):
        janela = [e for e in erros[i:] if (e[0] - erros[i][0]).total_seconds() <= JANELA_SEGUNDOS]
        if len(janela) >= ERROS_PARA_ALERTA:
            caminhos = sorted({e[1] for e in erros})
            print(f"  ALERTA {ip}: {len(erros)} erros 4xx no total, {len(janela)} dentro de {JANELA_SEGUNDOS}s")
            print(f"         caminhos: {', '.join(caminhos)}")
            break
