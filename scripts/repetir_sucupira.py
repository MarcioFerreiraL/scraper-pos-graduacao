#!/usr/bin/env python3
"""Rebaixa só projetos de pesquisa e a produção dos anos que faltam. Uso: python3 scripts/repetir_sucupira.py <dataset> 2021 2022"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import baixar as b

pasta = Path(sys.argv[1]).resolve() / "02-sucupira-api"
alvos = [("projetos", "projetos_pesquisa.json", "/data/observatorio/projeto_pesquisa", [("id-ies", b.IES_UPE)])]
alvos += [("producao", f"producao_{a}.json", "/data/observatorio/producao", [("ano-base", a), ("id-ies", b.IES_UPE)]) for a in sys.argv[2:]]
for sub, nome, caminho, filtros in alvos:
    try:
        itens, completo = b.paginar(caminho, filtros)
    except Exception as e:
        print("FALHOU", nome, e, flush=True)
        continue
    b.salvar_json(pasta / sub / nome, itens)
    b.registrar(pasta / sub, nome, url=f"{b.SUC}{caminho}?query=" + ";".join(f"{k}:({v})" for k, v in filtros),
                registros=len(itens), nota="paginação esgotada" if completo else "INCOMPLETO: a API deu erro 500 em algumas páginas de 50 registros, puladas (ver scripts/falhas_repeticao.json)")
    print("ok", nome, len(itens), completo, flush=True)
b.salvar_json(Path(sys.argv[1]).resolve() / "scripts" / "falhas_repeticao.json", b.FALHAS)
