"""Coleta os perfis do Observatório da Sucupira ligados à UPE (id-ies=5133).
listar        lista por ano x tipo de vínculo (id, nome, URL, dados básicos) -> pessoas.jsonl
detalhar      abre cada perfil: vínculos por ano (JSON do próprio site) + produções, projetos e teses (API aberta)
instituicao   página da UPE (/detalhamento/instituicoes/5133) em cada aba de ano
facetas       filtros (rótulos) da lista de perfis da UPE, por ano
atualizar     modo incremental (periódico): refaz só os anos em aberto, sem baixar de novo os perfis dos anos fechados
Usa o navegador (Playwright) como um usuário: não forja o token do site. Retoma de onde parou.
Uso: ~/.venvs/playwright/bin/python scripts/perfis_upe.py listar|consolidar|instituicao|facetas
     ~/.venvs/playwright/bin/python scripts/perfis_upe.py detalhar [limite] [worker/total]   ex.: detalhar 0 1/3
     TODOS_ANOS=1 -> clica os 13 anos de cada perfil (padrão: só os anos em que a pessoa aparece na lista da UPE)
     perfis_upe.py anos-alvo | listar-alvo ANOS | detalhar-alvo ANOS w/n | referencias-alvo ANOS | conferir-alvo ANOS | atualizar [ANOS]
       (ANOS = lista separada por vírgula, ex.: 2025; sem ANOS, vale ANOS_ALVO ou os anos em aberto do painel/anual.json)
DADOS PESSOAIS: a pasta 06-perfis-upe não vai para git (ver .gitignore da raiz)."""
import json, os, sys, time, hashlib, pathlib, socket, urllib.request, urllib.parse
socket.setdefaulttimeout(60)
from playwright.sync_api import sync_playwright
RAIZ = pathlib.Path(os.environ.get('DADOS_POS') or pathlib.Path.cwd() / 'dados').resolve() / '06-perfis-upe'  # pasta do dataset: variável DADOS_POS (padrão ./dados)
BASE = 'https://sucupira.capes.gov.br/observatorio'
API = 'https://apigw-proxy.capes.gov.br/observatorio/data'
ANOS = list(range(2025, 2012, -1))
VINCULOS = ['Docente', 'Discente', 'Egresso', 'Pós-doc', 'Participante externo', None]  # None = todos os vínculos juntos
PAUSA = 1.5   # segundos entre páginas: não sobrecarregar o servidor
TETO = 200    # a lista do site trava em 10.000 itens (200 páginas de 50)
PROPRIOS = {'Docente', 'Discente', 'Egresso', 'Pós-doc'}

def jl(path):
    return [json.loads(l) for l in open(path, encoding='utf-8')] if path.exists() else []

def purgar_anos(anos):
    """Tira da lista bruta e das partições os anos que vão ser refeitos."""
    for nome in ('lista_bruta.jsonl', 'particoes.jsonl'):
        p = RAIZ / nome
        if p.exists():
            linhas = [r for r in jl(p) if int(r['ano']) not in anos]
            p.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in linhas), encoding='utf-8')

def listar(anos=None, refazer=False):
    RAIZ.mkdir(exist_ok=True)
    anos = list(anos or ANOS)
    if refazer: purgar_anos(set(anos))
    feitos = {(r['ano'], r['vinculo']) for r in jl(RAIZ / 'particoes.jsonl')}
    with sync_playwright() as p, open(RAIZ / 'lista_bruta.jsonl', 'a', encoding='utf-8') as bruto, open(RAIZ / 'particoes.jsonl', 'a', encoding='utf-8') as part:
        pg = p.chromium.launch().new_page()
        for ano in anos:
            for v in VINCULOS:
                if (ano, v) in feitos: continue
                n = 0; pagina = 0; teto = False; falhas = 0; incompleta = False
                while True:
                    url = f"{BASE}/perfil?page={pagina}&size=50&ano-base={ano}&id-ies=5133" + (f"&tipo-vinculo={urllib.parse.quote(v)}" if v else '')
                    try:
                        with pg.expect_response(lambda r: '/api/data/observatorio/perfil?' in r.url, timeout=90000) as ri:
                            pg.goto(url)
                        d = ri.value.json()
                    except Exception as e:
                        falhas += 1
                        print('falha', ano, v, pagina, falhas, str(e)[:60], flush=True); time.sleep(5 * falhas)
                        if falhas >= 6: incompleta = True; break   # não corta em silêncio: a partição fica marcada
                        continue
                    falhas = 0
                    c = d.get('content') or []
                    if not c: break
                    for r in c:
                        bruto.write(json.dumps({'ano': ano, 'vinculo': v or 'TODOS', **r}, ensure_ascii=False) + '\n')
                    bruto.flush(); n += len(c); pagina += 1
                    if len(c) < 50: break
                    if pagina >= TETO: teto = True; break
                    time.sleep(PAUSA)
                part.write(json.dumps({'ano': ano, 'vinculo': v, 'registros': n, 'bateu_teto': teto, 'incompleta': incompleta}) + '\n'); part.flush()
                print(ano, v, n, 'TETO' if teto else '', 'INCOMPLETA' if incompleta else '', flush=True)
    consolidar()

def consolidar():
    pessoas = {}
    for r in jl(RAIZ / 'lista_bruta.jsonl'):
        x = pessoas.setdefault(r['idPessoa'], {
            'idPessoa': r['idPessoa'], 'nome': r['nomePessoa'],
            'url': f"{BASE}/detalhamento/perfis/{r['idPessoa']}",
            'grau': r.get('grauAcademico'), 'anoTitulacao': r.get('anoTitulacao'),
            'iesTitulacao': r.get('nomeIesTitulacao'), 'siglaIesTitulacao': r.get('siglaIesTitulacao'),
            'paisIesTitulacao': r.get('paisIesTitulacao'), 'areaTitulacao': r.get('nomeAreaTitulacao'),
            'identificadores': r.get('identificadores'), 'listas': []})
        if [r['ano'], r['vinculo']] not in x['listas']: x['listas'].append([r['ano'], r['vinculo']])
    for x in pessoas.values():
        x['titulacao_upe'] = 'UPE' in (x['siglaIesTitulacao'] or '') or 'UNIVERSIDADE DE PERNAMBUCO' in (x['iesTitulacao'] or '').upper()
    with open(RAIZ / 'pessoas.jsonl', 'w', encoding='utf-8') as f:
        for x in pessoas.values(): f.write(json.dumps(x, ensure_ascii=False) + '\n')
    print('pessoas distintas:', len(pessoas), '| com titulação na UPE:', sum(x['titulacao_upe'] for x in pessoas.values()))

def _get(rota, query, pagina, size):
    """Usa o curl: o urllib do Python esperava 30 s em respostas vazias (chunked sem fechar a conexão)."""
    import subprocess
    for t in range(3):
        try:
            r = subprocess.run(['curl', '-sf', '-m', '60', '-G', f"{API}/{rota}", '--data-urlencode', f'query={query}',
                                '--data', f'page={pagina}&size={size}'], capture_output=True, timeout=75)
            if r.returncode == 0 and r.stdout: return json.loads(r.stdout)
        except Exception: pass
        time.sleep(2 + 3 * t)
    return None

def api(rota, query, size=10):
    """Lê em páginas de 10; se uma página falhar (erro 500 de um registro isolado), relê item a item."""
    out = []; pagina = 0
    while pagina < 400:
        d = _get(rota, query, pagina, size)
        if d is None:
            for i in range(size):
                d1 = _get(rota, query, pagina * size + i, 1)
                if d1 is None: out.append({'_erro_item': pagina * size + i}); continue
                out += d1.get('content') or []
            c = [1] * size   # não sabemos o fim; segue até uma página vazia
            d = {'content': c, '_recuperada': True}
            nxt = _get(rota, query, pagina + 1, size)
            if nxt is not None and not (nxt.get('content') or []): break
        else:
            c = d.get('content') or []
            out += c
            if len(c) < size: break
        pagina += 1
        time.sleep(0.3)
    return out

def dedup(regs):
    vistos = set(); res = []
    for r in regs:
        if not isinstance(r, dict) or '_erro_item' in r: res.append(r); continue
        # Cada registro da Sucupira tem id próprio: o mesmo trabalho ligado a dois programas são dois registros e os dois contam.
        # Só o mesmo id repetido (páginas que se sobrepõem) é duplicata.
        if r.get('id') is not None:
            k = f"id:{r['id']}"
            if k in vistos: continue
            vistos.add(k); res.append(r); continue
        aut = ';'.join(sorted(str(a.get('nomePessoa') or a.get('nome') or a) for a in (r.get('autores') or [])))
        k = hashlib.sha1(f"{r.get('titulo') or r.get('nomeProducao') or r.get('id')}|{aut}".encode()).hexdigest()
        if k in vistos: continue
        vistos.add(k); res.append(r)
    return res

def detalhar(limite=None, fatia=None):
    pasta = RAIZ / 'detalhes'; pasta.mkdir(exist_ok=True)
    w, n = (int(a) for a in fatia.split('/')) if fatia else (1, 1)
    todos_anos = bool(os.environ.get('TODOS_ANOS'))
    pessoas = jl(RAIZ / 'pessoas.jsonl')
    pessoas.sort(key=lambda x: (not any(v in PROPRIOS for _, v in x['listas']), x['idPessoa']))  # quem tem vínculo próprio primeiro
    pend = [x for x in pessoas if x['idPessoa'] % n == w - 1 and not (pasta / f"{x['idPessoa']}.json").exists()]
    if limite and int(limite): pend = pend[:int(limite)]
    print(f'worker {w}/{n} a detalhar:', len(pend), flush=True)
    t0 = time.time(); erros = open(RAIZ / 'erros.jsonl', 'a', encoding='utf-8')
    with sync_playwright() as p:
        pg = p.chromium.launch().new_page(viewport={'width': 1280, 'height': 900}); caps = []
        pg.set_default_timeout(45000); pg.set_default_navigation_timeout(45000)
        pg.on('response', lambda r: caps.append(r) if '/api/data/observatorio/perfil/' in r.url else None)
        for i, x in enumerate(pend):
            pid = x['idPessoa']; caps.clear()
            try:
                pg.goto(x['url'], wait_until='domcontentloaded')
                for _ in range(60):
                    if any(r.url.rstrip('/').endswith(f'/perfil/{pid}') for r in caps) and any(r.url.endswith('/coletas') for r in caps): break
                    pg.wait_for_timeout(250)
                base = next(r.json() for r in caps if r.url.rstrip('/').endswith(f'/perfil/{pid}'))
                anos = [c['anoColeta'] for c in next(r.json() for r in caps if r.url.endswith('/coletas'))]
                da_lista = {str(a) for a, _ in x['listas']}
                por_ano = {str(base.get('anoBase')): base.get('observatorio')}
                for a in anos:
                    if a in por_ano or (not todos_anos and str(a) not in da_lista): continue
                    with pg.expect_response(lambda r, a=a: r.url.endswith(f'/perfil/{pid}?ano={a}'), timeout=60000) as ri:
                        pg.get_by_role('button', name=str(a), exact=True).click()
                    por_ano[str(a)] = ri.value.json().get('observatorio'); time.sleep(0.3)
                reg = {**{k: v for k, v in base.items() if k != 'observatorio'}, 'url': x['url'], 'listas': x['listas'],
                       'anos_disponiveis': anos, 'anos_coletados': sorted(por_ano), 'vinculos_por_ano': por_ano,
                       'producoes': dedup(api('observatorio/producao', f'id-pessoa:({pid})', 50)),
                       'projetos_pesquisa': dedup(api('observatorio/projeto_pesquisa', f'id-pessoa:({pid})', 50)),
                       'teses_dissertacoes': dedup(api('catalogo/producao', f'id-pessoa:({pid})'))}
            except Exception as e:
                print('erro', pid, str(e)[:80], flush=True)
                erros.write(json.dumps({'idPessoa': pid, 'erro': str(e)[:200]}, ensure_ascii=False) + '\n'); erros.flush(); time.sleep(3); continue
            (pasta / f'{pid}.json').write_text(json.dumps(reg, ensure_ascii=False), encoding='utf-8')
            if i % 25 == 0:
                seg = (time.time() - t0) / (i + 1)
                print(f'{i + 1}/{len(pend)} | {seg:.1f}s/perfil | faltam ~{seg * (len(pend) - i - 1) / 3600:.1f} h', flush=True)
            time.sleep(PAUSA)

def instituicao(anos=None, refazer=False):
    """Página da UPE: cada aba de ano (situação atual + 2025..2013), guardando as respostas que a própria página recebe.
    Com `anos`, só essas abas (e refazendo, se pedido)."""
    pasta = RAIZ / 'instituicao'; pasta.mkdir(exist_ok=True)
    with sync_playwright() as p:
        pg = p.chromium.launch().new_page(viewport={'width': 1280, 'height': 900}); caps = {}
        def cap(r):
            if '/api/data/' in r.url and r.request.method == 'GET':
                try: caps[r.url] = r.json()
                except Exception: caps[r.url] = {'_status': r.status}
        pg.on('response', cap)
        for rotulo in (['atual'] if not anos else []) + [str(a) for a in (anos or ANOS)]:
            if (pasta / f'{rotulo}.json').exists() and not refazer: continue
            caps.clear()
            pg.goto(f'{BASE}/detalhamento/instituicoes/5133', wait_until='domcontentloaded'); pg.wait_for_timeout(4000)
            if rotulo != 'atual':
                pg.get_by_role('button', name=rotulo, exact=True).first.click(); pg.wait_for_timeout(4000)
            for sec in ['Perfis', 'Programas', 'Produções', 'Projetos', 'Teses']:   # abre as seções recolhíveis
                for b in pg.get_by_text(sec).all()[:2]:
                    try: b.click(timeout=2000); pg.wait_for_timeout(1500)
                    except Exception: pass
            (pasta / f'{rotulo}.json').write_text(json.dumps({'ano': rotulo, 'respostas': caps}, ensure_ascii=False), encoding='utf-8')
            print('instituicao', rotulo, len(caps), 'respostas', flush=True); time.sleep(PAUSA)

def facetas():
    """Rótulos (facetas) do Observatório. O site chama /api/facetas/... sem o filtro da UPE (com filtro dá 404),
    então estes totais são NACIONAIS; os totais da UPE vêm da contagem da lista (particoes.jsonl)."""
    pasta = RAIZ / 'facetas'; pasta.mkdir(exist_ok=True)
    with sync_playwright() as p:
        pg = p.chromium.launch().new_page(viewport={'width': 1280, 'height': 900}); caps = {}
        pg.on('response', lambda r: caps.__setitem__(r.url, {'status': r.status, 'corpo': r.json() if r.status == 200 else None}) if '/api/facetas/' in r.url else None)
        pg.goto(f'{BASE}/perfil?ano-base=2024&id-ies=5133&size=50', wait_until='domcontentloaded'); pg.wait_for_timeout(6000)
        (pasta / 'nacional.json').write_text(json.dumps(caps, ensure_ascii=False), encoding='utf-8')
        print('facetas', len(caps), 'respostas', flush=True)

def instituicao_listas(anos=None, refazer=False):
    """Listas completas da UPE por ano (a página só mostra 5 de cada): programas, produções, projetos e teses, pela API aberta."""
    pasta = RAIZ / 'instituicao'; pasta.mkdir(exist_ok=True)
    for a in (anos or ANOS):
        f = pasta / f'listas_{a}.json'
        if f.exists() and not refazer: continue
        q = f'id-ies:(5133);ano-base:({a})'
        reg = {'ano': a, 'programas': api('observatorio/ppg', q, 50),
               'producoes': dedup(api('observatorio/producao', q, 50)),
               'projetos_pesquisa': dedup(api('observatorio/projeto_pesquisa', q, 50)),
               'teses_dissertacoes': dedup(api('catalogo/producao', q, 10))}
        f.write_text(json.dumps(reg, ensure_ascii=False), encoding='utf-8')
        print('listas', a, {k: len(v) for k, v in reg.items() if isinstance(v, list)}, flush=True)

def completar():
    """Abre de novo só os perfis a que faltam anos que a lista (refeita) passou a apontar (falta_anos.json)."""
    falta = json.load(open(RAIZ / 'falta_anos.json')); pend = list(falta.items()); print('a completar:', len(pend), flush=True)
    with sync_playwright() as p:
        pg = p.chromium.launch().new_page(viewport={'width': 1280, 'height': 900}); caps = []
        pg.set_default_timeout(45000); pg.set_default_navigation_timeout(45000)
        pg.on('response', lambda r: caps.append(r) if '/api/data/observatorio/perfil/' in r.url else None)
        for i, (pid, anos) in enumerate(pend):
            f = RAIZ / 'detalhes' / f'{pid}.json'; d = json.load(open(f, encoding='utf-8'))
            if all(a in d['vinculos_por_ano'] for a in anos): continue
            caps.clear()
            try:
                pg.goto(f"{BASE}/detalhamento/perfis/{pid}", wait_until='domcontentloaded')
                for _ in range(60):
                    if any(r.url.rstrip('/').endswith(f'/perfil/{pid}') for r in caps) and any(r.url.endswith('/coletas') for r in caps): break
                    pg.wait_for_timeout(250)
                for a in anos:
                    with pg.expect_response(lambda r, a=a: r.url.endswith(f'/perfil/{pid}?ano={a}'), timeout=45000) as ri:
                        pg.get_by_role('button', name=a, exact=True).click()
                    d['vinculos_por_ano'][a] = ri.value.json().get('observatorio'); time.sleep(0.3)
                d['anos_coletados'] = sorted(d['vinculos_por_ano']); d['listas'] = d.get('listas')
                f.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
            except Exception as e:
                print('erro', pid, str(e)[:80], flush=True)
            if i % 50 == 0: print(i + 1, '/', len(pend), flush=True)
            time.sleep(PAUSA)

def conferir():
    """Verificação cruzada: lista x perfis x CAPES/Geocapes x catálogo. Grava 06-perfis-upe/conferencia.md (só agregados)."""
    import csv, glob, collections as C
    raiz = RAIZ.parent
    lista = C.defaultdict(set)                       # (ano, vínculo) -> ids na lista
    for r in jl(RAIZ / 'lista_bruta.jsonl'): lista[(r['ano'], r['vinculo'])].add(r['idPessoa'])
    perfis = C.defaultdict(set); matric = C.defaultdict(set); titul = C.defaultdict(set); progs = C.defaultdict(set)
    n = erros_item = sem_ano = 0; fora_lista = 0
    for f in (RAIZ / 'detalhes').glob('*.json'):
        d = json.load(open(f, encoding='utf-8')); n += 1; pid = d['idPessoa']
        for k in ('producoes', 'projetos_pesquisa', 'teses_dissertacoes'):
            erros_item += sum(1 for r in d[k] if isinstance(r, dict) and '_erro_item' in r)
        for a, v in d['vinculos_por_ano'].items():
            for x in v or []:
                if x.get('idIes') != 5133: continue
                a_ = int(a); perfis[(a_, x['tipoVinculo'])].add(pid); progs[a_].add(x.get('idPrograma'))
                if x['tipoVinculo'] == 'Discente':
                    sit = (x.get('situacaoDiscente') or '').upper()
                    if sit == 'MATRICULADO': matric[a_].add(pid)
                    if sit == 'TITULADO': titul[a_].add(pid)
    L = ['# Conferência da coleta do Observatório (UPE, 2013-2025)', '', f'Gerado em {time.strftime("%Y-%m-%d %H:%M")} por `scripts/perfis_upe.py conferir`. Só agregados (sem nomes).', '',
         f'- Perfis coletados: {n} | pessoas em pessoas.jsonl: {len(jl(RAIZ / "pessoas.jsonl"))}',
         f'- Registros de produção/projeto/tese que a API não devolveu (`_erro_item`): {erros_item}',
         f'- Linhas em erros.jsonl (tentativas que falharam; perfis refeitos depois): {len(jl(RAIZ / "erros.jsonl"))}', '',
         '## 1. Pessoas por ano e vínculo: lista do site x vínculos dentro do perfil', '',
         '| Ano | Vínculo | Na lista | No perfil (id-ies 5133) | Diferença |', '| --- | --- | ---: | ---: | ---: |']
    for ano in ANOS:
        for v in VINCULOS[:-1]:
            a, b = len(lista.get((ano, v), ())), len(perfis.get((ano, v), ()))
            if a or b: L.append(f'| {ano} | {v} | {a} | {b} | {b - a:+d} |')
    L += ['', '## 2. Corte "todos os vínculos" x união dos cortes por tipo', '', '| Ano | TODOS | União dos tipos | Só no TODOS |', '| --- | ---: | ---: | ---: |']
    for ano in ANOS:
        t = lista.get((ano, 'TODOS'), set()); u = set().union(*[lista.get((ano, v), set()) for v in VINCULOS[:-1]])
        L.append(f'| {ano} | {len(t)} | {len(u)} | {len(t - u)} |')
    cap = C.defaultdict(lambda: C.Counter())
    cp = raiz / '05-upe-totais' / 'discentes_por_programa.csv'
    if cp.exists():
        for r in csv.DictReader(open(cp, encoding='utf-8')): cap[int(r['ano'])][r['situacao']] += int(r['discentes'])
    gp = raiz / '03-geocapes' / 'discentes_upe.json'
    geo = {g['Ano']: g for g in json.load(open(gp, encoding='utf-8'))} if gp.exists() else {}
    L += ['', '## 3. Discentes (perfil do Observatório) x CAPES x Geocapes', '',
          'Perfil = pessoas distintas com vínculo de discente, situação MATRICULADO/TITULADO, no ano da coleta. CAPES = `05-upe-totais/discentes_por_programa.csv`. Geocapes = `03-geocapes/discentes_upe.json`.', '',
          '| Ano | Matriculados (perfil) | Matriculados (CAPES) | Matriculados (Geocapes) | Titulados (perfil) | Titulados (CAPES) |', '| --- | ---: | ---: | ---: | ---: | ---: |']
    for ano in ANOS:
        g = geo.get(ano); gm = sum(g[k] for k in g if k.endswith('Matriculado')) if g else '-'
        L.append(f'| {ano} | {len(matric.get(ano, ()))} | {cap[ano]["MATRICULADO"] or "-"} | {gm} | {len(titul.get(ano, ()))} | {cap[ano]["TITULADO"] or "-"} |')
    dp = raiz / '05-upe-totais' / 'docentes_pessoas_por_ano.csv'
    L += ['', '## 4. Docentes: perfil x CAPES', '', '| Ano | Docentes (perfil) | Docentes (CAPES, pessoas únicas) |', '| --- | ---: | ---: |']
    cd = {int(r['ano']): r['pessoas_unicas'] for r in csv.DictReader(open(dp, encoding='utf-8'))} if dp.exists() else {}
    for ano in ANOS: L.append(f'| {ano} | {len(perfis.get((ano, "Docente"), ()))} | {cd.get(ano, "-")} |')
    L += ['', '## 5. Página da UPE por ano: programas e teses', '', '| Ano | Programas (página) | Programas distintos nos vínculos | Teses/dissertações (página, sem duplicatas) | Registros ilegíveis |', '| --- | ---: | ---: | ---: | ---: |']
    for ano in ANOS:
        f = RAIZ / 'instituicao' / f'listas_{ano}.json'
        if not f.exists(): L.append(f'| {ano} | sem arquivo | | | |'); continue
        d = json.load(open(f, encoding='utf-8')); t = d['teses_dissertacoes']
        L.append(f'| {ano} | {len(d["programas"])} | {len(progs.get(ano, ()))} | {sum(1 for r in t if "_erro_item" not in r)} | {sum(1 for r in t if "_erro_item" in r)} |')
    (RAIZ / 'conferencia.md').write_text('\n'.join(L) + '\n', encoding='utf-8'); print('\n'.join(L))

# ---------- modo incremental (periódico) ----------
def anos_alvo(argv=None):
    """ANOS na linha de comando > variável ANOS_ALVO > anos em aberto do painel/anual.json (+ o ano seguinte, se o site já tiver lista)."""
    txt = (argv[0] if argv else '') or os.environ.get('ANOS_ALVO', '')
    if txt == 'auto': txt = os.environ.get('ANOS_ALVO', '')
    if txt: return sorted({int(x) for x in txt.replace(' ', '').split(',') if x})
    painel = RAIZ.parent / 'painel' / 'anual.json'
    series = json.loads(painel.read_text(encoding='utf-8'))['series'] if painel.exists() else {}
    abertos = [int(a) for a, v in series.items() if not v.get('fechado')]
    ultimo = max([int(a) for a in series] or [ANOS[0]])
    if _ano_tem_lista(ultimo + 1): abertos.append(ultimo + 1)
    return sorted(set(abertos)) or [ultimo]

def _ano_tem_lista(ano):
    try:
        with sync_playwright() as p:
            pg = p.chromium.launch().new_page()
            with pg.expect_response(lambda r: '/api/data/observatorio/perfil?' in r.url, timeout=60000) as ri:
                pg.goto(f"{BASE}/perfil?page=0&size=1&ano-base={ano}&id-ies=5133")
            return bool(ri.value.json().get('content'))
    except Exception: return False

def listar_alvo(anos):
    """Refaz a lista dos anos-alvo e grava alvo.jsonl (só ids e partições: sem nomes), que os processos de detalhar-alvo usam."""
    listar(anos, refazer=True)
    alvo = {}
    for x in jl(RAIZ / 'pessoas.jsonl'):
        ls = [l for l in x['listas'] if int(l[0]) in anos]
        if ls: alvo[x['idPessoa']] = {'idPessoa': x['idPessoa'], 'listas': x['listas'] if os.environ.get('LISTAS_COMPLETAS') else ls}
    with open(RAIZ / 'alvo.jsonl', 'w', encoding='utf-8') as f:
        for v in alvo.values(): f.write(json.dumps(v, ensure_ascii=False) + '\n')
    print('alvo:', len(alvo), 'pessoas nos anos', anos, flush=True)

CAMPOS_SEM_NOME = ('id', 'idPessoa', 'anoBase', 'nomePaisPessoa', 'grauAcademico', 'anoTitulacao', 'siglaIesTitulacao', 'nomeIesTitulacao', 'nomeAreaTitulacao')

def detalhar_alvo(anos, fatia=None):
    """Para cada pessoa de alvo.jsonl lê só os vínculos dos anos-alvo (sem produções: elas vêm das listas da UPE). Não grava nomes nem identificadores.
    Se o perfil já existe (coleta completa local), atualiza só esses anos dentro dele."""
    pasta = RAIZ / 'detalhes'; pasta.mkdir(exist_ok=True)
    w, n = (int(a) for a in fatia.split('/')) if fatia else (1, 1)
    alvo = [x for x in jl(RAIZ / 'alvo.jsonl') if x['idPessoa'] % n == w - 1]
    pend = []
    for x in alvo:
        f = pasta / f"{x['idPessoa']}.json"
        if f.exists() and all(str(a) in json.load(open(f, encoding='utf-8')).get('_alvo_ok', []) for a in anos): continue
        pend.append(x)
    print(f'worker {w}/{n}: {len(pend)} perfis a ler (anos {anos})', flush=True)
    t0 = time.time(); erros = open(RAIZ / 'erros.jsonl', 'a', encoding='utf-8')
    with sync_playwright() as p:
        pg = p.chromium.launch().new_page(viewport={'width': 1280, 'height': 900}); caps = []
        pg.set_default_timeout(45000); pg.set_default_navigation_timeout(45000)
        pg.on('response', lambda r: caps.append(r) if '/api/data/observatorio/perfil/' in r.url else None)
        for i, x in enumerate(pend):
            pid = x['idPessoa']; caps.clear(); por_ano = None
            for tentativa in range(3):
                try:
                    caps.clear()
                    pg.goto(f"{BASE}/detalhamento/perfis/{pid}", wait_until='domcontentloaded')
                    for _ in range(60):
                        if any(r.url.rstrip('/').endswith(f'/perfil/{pid}') for r in caps) and any(r.url.endswith('/coletas') for r in caps): break
                        pg.wait_for_timeout(250)
                    base = next(r.json() for r in caps if r.url.rstrip('/').endswith(f'/perfil/{pid}'))
                    disponiveis = [c['anoColeta'] for c in next(r.json() for r in caps if r.url.endswith('/coletas'))]
                    por_ano = {str(base.get('anoBase')): base.get('observatorio')}
                    for a in anos:
                        if str(a) in por_ano or a not in disponiveis and str(a) not in map(str, disponiveis): continue
                        with pg.expect_response(lambda r, a=a: r.url.endswith(f'/perfil/{pid}?ano={a}'), timeout=60000) as ri:
                            pg.get_by_role('button', name=str(a), exact=True).click()
                        por_ano[str(a)] = ri.value.json().get('observatorio'); time.sleep(0.3)
                    break
                except Exception as e:
                    por_ano = None
                    if tentativa == 2:
                        print('erro', pid, str(e)[:80], flush=True)
                        erros.write(json.dumps({'idPessoa': pid, 'erro': str(e)[:200]}, ensure_ascii=False) + '\n'); erros.flush()
                    time.sleep(3 * (tentativa + 1))
            if por_ano is None: continue
            f = pasta / f'{pid}.json'
            if f.exists(): reg = json.load(open(f, encoding='utf-8'))
            else: reg = {**{k: base.get(k) for k in CAMPOS_SEM_NOME}, 'listas': x['listas'], 'anos_disponiveis': disponiveis, 'vinculos_por_ano': {},
                         'producoes': [], 'projetos_pesquisa': [], 'teses_dissertacoes': [], '_parcial': True}
            for a in anos: reg['vinculos_por_ano'].pop(str(a), None)
            for a, v in por_ano.items():
                if int(a) in anos: reg['vinculos_por_ano'][a] = [{k: val for k, val in x.items() if k != 'orientacao'} for x in (v or [])]   # sem nomes de orientadores
            reg['anos_coletados'] = sorted(reg['vinculos_por_ano']); reg['_alvo_ok'] = sorted(set(reg.get('_alvo_ok', [])) | {str(a) for a in anos})
            f.write_text(json.dumps(reg, ensure_ascii=False), encoding='utf-8')
            if i % 50 == 0:
                seg = (time.time() - t0) / (i + 1)
                print(f'{i + 1}/{len(pend)} | {seg:.1f}s/perfil | faltam ~{seg * (len(pend) - i - 1) / 3600:.1f} h', flush=True)
            time.sleep(PAUSA)

def referencias_alvo(anos):
    """Página e listas da UPE (programas, produções, projetos, teses) dos anos-alvo, refeitas."""
    instituicao(anos, refazer=True); instituicao_listas(anos, refazer=True)

def conferir_alvo(anos):
    """Lista do site x vínculos lidos nos perfis, só nos anos-alvo. Sai com erro se faltar gente (não deixa publicar painel incompleto)."""
    import collections as C
    esperado = C.defaultdict(set); lido = C.defaultdict(set)
    for r in jl(RAIZ / 'alvo.jsonl'):
        for a, v in r['listas']:
            if int(a) in anos and v and v != 'TODOS': esperado[(int(a), v)].add(r['idPessoa'])
    for f in (RAIZ / 'detalhes').glob('*.json'):
        d = json.load(open(f, encoding='utf-8'))
        for a, vs in d['vinculos_por_ano'].items():
            if int(a) in anos:
                for x in vs or []:
                    if x.get('idIes') == 5133: lido[(int(a), x['tipoVinculo'])].add(d['idPessoa'])
    ruim = False
    for k in sorted(set(esperado) | set(lido)):
        e, l = len(esperado.get(k, ())), len(lido.get(k, ())); dif = l - e
        if abs(dif) > max(2, 0.01 * e): ruim = True
        print(f'{k[0]} {k[1]:<22} lista {e:>5} | perfis {l:>5} | {dif:+d}' + ('  <-- DIVERGE' if abs(dif) > max(2, 0.01 * e) else ''))
    if not esperado: print('nenhuma pessoa na lista dos anos-alvo'); ruim = True
    if ruim: sys.exit('conferência falhou: painel não deve ser atualizado')

def atualizar(anos):
    """Tudo em um processo só: lista, perfis, listas da UPE, conferência, painel e apresentação. No GitHub Actions os passos rodam separados (ver .github/workflows)."""
    import subprocess
    print('anos-alvo:', anos, flush=True)
    listar_alvo(anos); detalhar_alvo(anos); referencias_alvo(anos); conferir_alvo(anos)
    aqui = pathlib.Path(__file__).resolve().parent; env = {**os.environ, 'ANOS_ALVO': ','.join(map(str, anos)), 'DADOS_POS': str(RAIZ.parent)}
    for s in ('gerar_painel.py', 'gerar_apresentacao.py'): subprocess.run([sys.executable, str(aqui / s)], check=True, env=env)

if __name__ == '__main__':
    modo = sys.argv[1]
    if modo == 'detalhar': detalhar(*(sys.argv[2:4]))
    elif modo == 'anos-alvo': print(','.join(map(str, anos_alvo(sys.argv[2:3]))))
    elif modo in ('listar-alvo', 'referencias-alvo', 'conferir-alvo', 'atualizar'):
        {'listar-alvo': listar_alvo, 'referencias-alvo': referencias_alvo, 'conferir-alvo': conferir_alvo, 'atualizar': atualizar}[modo](anos_alvo(sys.argv[2:3]))
    elif modo == 'detalhar-alvo': detalhar_alvo(anos_alvo(sys.argv[2:3]), *(sys.argv[3:4]))
    else: {'listar': listar, 'consolidar': consolidar, 'instituicao': instituicao, 'instituicao_listas': instituicao_listas, 'facetas': facetas, 'conferir': conferir, 'completar': completar}[modo]()
