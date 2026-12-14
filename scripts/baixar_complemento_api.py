#!/usr/bin/env python3
"""Complementa 02-sucupira-api: disciplinas de todos os anos (2013 a 2025) e atos normativos por programa.
Uso: python3 -I scripts/baixar_complemento_api.py <pasta-do-dataset>
Só biblioteca padrão. Pausa de 1,2 s entre chamadas; arquivos já baixados são pulados.
Atos normativos: portarias de criação, reconhecimento e renovação (públicas). Não traz dados de pessoas."""
import json, sys, time, urllib.parse, urllib.request, pathlib, datetime as dt

SUC = 'https://apigw-proxy.capes.gov.br/observatorio'
RAIZ = pathlib.Path(sys.argv[1]).resolve() / '02-sucupira-api'
FALHAS = []

def get(url, tentativas=4):
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'dataset-pos/1.0'}), timeout=45) as r:
                return json.loads(r.read())
        except Exception as e:
            ultimo = e; time.sleep(2 * (i + 1))
    raise ultimo

def paginar(caminho, filtros, tamanho=50, limite=60):
    itens, vistos = [], set()
    for p in range(limite):
        q = urllib.parse.quote(';'.join(f'{k}:({v})' for k, v in filtros))
        try: lote = get(f'{SUC}{caminho}?query={q}&page={p}&size={tamanho}').get('content') or []
        except Exception as e:
            FALHAS.append(f'{caminho} {filtros} página {p}: {e}')
            if p == 0: return None
            continue
        novos = [x for x in lote if json.dumps(x, sort_keys=True) not in vistos]
        for x in novos: vistos.add(json.dumps(x, sort_keys=True))
        itens += novos
        time.sleep(1.2)
        if len(lote) < tamanho or not novos: break
    return itens

def origem(pasta, nome, **info):
    f = pasta / '_origem.json'
    d = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    d[nome] = {'baixado_em': dt.date.today().isoformat(), **info}
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')

def gravar(sub, nome, dados, url):
    pasta = RAIZ / sub; pasta.mkdir(parents=True, exist_ok=True)
    (pasta / nome).write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding='utf-8')
    origem(pasta, nome, url=url, registros=len(dados))
    print('ok', sub, nome, len(dados), flush=True)

# programas da UPE em cada ano (já coletados em programas/programas_AAAA.json)
for ano in range(2013, 2026):
    arq = RAIZ / 'programas' / f'programas_{ano}.json'
    if not arq.exists(): continue
    L = json.loads(arq.read_text(encoding='utf-8')); L = L.get('data', L) if isinstance(L, dict) else L
    for p in L:
        i = p['idPrograma']; nome = f'{i}_{ano}.json'
        if (RAIZ / 'disciplinas' / nome).exists(): continue
        d = paginar('/data/observatorio/disciplina', [('ano-base', ano), ('id-programa', i)])
        if d is not None: gravar('disciplinas', nome, d, f'{SUC}/data/observatorio/disciplina?query=ano-base:({ano});id-programa:({i})')

# atos normativos de cada programa atual (situação online)
atuais = json.loads((RAIZ / 'programas' / 'programas_atuais.json').read_text(encoding='utf-8'))
atuais = atuais.get('data', atuais) if isinstance(atuais, dict) else atuais
for p in atuais:
    i = p['idPrograma']; nome = f'{i}.json'
    if (RAIZ / 'atos-normativos' / nome).exists(): continue
    d = paginar('/data/online/atos_normativos', [('id-programa', i)], tamanho=200)
    if d is not None: gravar('atos-normativos', nome, d, f'{SUC}/data/online/atos_normativos?query=id-programa:({i})')

print('falhas:', len(FALHAS)); [print(' ', f) for f in FALHAS[:20]]
