"""Reúne os dados da pós-graduação da UPE em poucos JSONs estruturados para o dashboard, SÓ AGREGADOS (sem nomes).
Entrada: 06-perfis-upe (perfis, listas da UPE por ano), 05-upe-totais (CAPES), 03-geocapes,
         02-sucupira-api (opcional: cursos, áreas, linhas de pesquisa, disciplinas e atos normativos por programa).
Saída:   painel/anual.json, painel/programas.json, painel/pessoas.json, painel/qualidade.json
Uso: python3 scripts/gerar_painel.py   (usa só a biblioteca padrão)
Modo incremental: ANOS_ALVO=2025 python3 scripts/gerar_painel.py
  recalcula só esses anos a partir dos perfis/listas coletados e reaproveita os outros anos do painel/ já gravado (cache versionado).
  pessoas.json (distribuições de todos os anos) só é refeito na coleta completa."""
import os, re, csv, json, glob, time, unicodedata, collections as C, pathlib
RAIZ = pathlib.Path(os.environ.get('DADOS_POS') or pathlib.Path.cwd() / 'dados').resolve()  # pasta do dataset: variável DADOS_POS (padrão ./dados)
P6 = RAIZ / '06-perfis-upe'; OUT = RAIZ / 'painel'; OUT.mkdir(exist_ok=True)
ALVO = sorted({int(x) for x in os.environ.get('ANOS_ALVO', '').replace(' ', '').split(',') if x})   # vazio = coleta completa
def _cache(nome):
    p = OUT / nome
    try: return json.loads(p.read_text(encoding='utf-8')) if ALVO and p.exists() else None
    except Exception: return None
C_ANUAL = _cache('anual.json'); C_PROG = _cache('programas.json'); C_PESS = _cache('pessoas.json')
_anos_dados = [int(m.group(1)) for f in glob.glob(str(P6 / 'instituicao' / 'listas_*.json')) if (m := re.search(r'listas_(\d{4})\.json$', f))]
_anos_dados += [int(a) for a in (C_ANUAL or {}).get('series', {})] + ALVO + [2025]
ANOS = list(range(2013, max(_anos_dados) + 1))
TIPOS = {'Docente': 'docentes', 'Discente': 'discentes', 'Egresso': 'egressos', 'Pós-doc': 'posdoc'}

SIGLAS_UPE = {'UPE', 'FESP/UPE'}
PROPRIOS = {'Docente', 'Discente', 'Egresso', 'Pós-doc'}   # vínculos de gente da UPE; participante externo é de outra instituição e fica de fora

def norm(s): return ''.join(c for c in unicodedata.normalize('NFD', (s or '').upper()) if unicodedata.category(c) != 'Mn').strip()
def top(c, n=15): return [{'nome': k if k is not None else '(sem informação)', 'total': v} for k, v in c.most_common(n)]
def ano_de(s):
    try: return int(str(s)[:4])
    except Exception: return None
def ler_csv(nome):
    p = RAIZ / '05-upe-totais' / nome
    return list(csv.DictReader(open(p, encoding='utf-8'))) if p.exists() else []

# ---------- 1. perfis ----------
pessoas_ano = C.defaultdict(lambda: C.defaultdict(set))          # ano -> tipo -> ids
disc_sit = C.defaultdict(lambda: C.defaultdict(set))             # ano -> situação -> ids
grau_pessoa = C.defaultdict(lambda: C.defaultdict(set))          # ano -> pessoa -> graus dos vínculos de matriculado
disc_grau = C.defaultdict(lambda: C.defaultdict(set))            # ano -> grau (matriculados) -> ids
ingress = C.defaultdict(set)                                     # ano -> discentes com matrícula no ano
doc_vals = C.defaultdict(lambda: C.defaultdict(lambda: C.defaultdict(set)))   # ano -> pessoa -> dimensão -> valores nos vínculos do ano
doc_cat = C.defaultdict(lambda: C.defaultdict(set)); doc_reg = C.defaultdict(lambda: C.defaultdict(set)); doc_vinc = C.defaultdict(lambda: C.defaultdict(set))
egr_ano = C.defaultdict(set)                                     # ano de egresso -> ids
prog_pessoas = C.defaultdict(lambda: C.defaultdict(lambda: C.defaultdict(set)))   # idPrograma -> ano -> chave -> ids
prog_nome = {}
origem_ext = C.defaultdict(C.Counter); origem_pd = C.Counter()
todas = set(); nacion = C.Counter(); grau_tit = C.Counter(); ies_tit = C.Counter(); area_tit = C.Counter(); ano_tit = C.Counter(); tit_upe = 0
n_perfis = 0; n_vinc = 0
prod_pessoa = C.Counter(); proj_pessoa = C.Counter()
for f in glob.glob(str(P6 / 'detalhes' / '*.json')):
    d = json.load(open(f, encoding='utf-8')); pid = d['idPessoa']
    if not any(x.get('idIes') == 5133 and x.get('tipoVinculo') in PROPRIOS for vs in d['vinculos_por_ano'].values() for x in vs or []): continue   # só participante externo (outra instituição): não entra
    n_perfis += 1; todas.add(pid)
    nacion[d.get('nomePaisPessoa')] += 1; grau_tit[d.get('grauAcademico')] += 1
    sig = d.get('siglaIesTitulacao') or d.get('nomeIesTitulacao'); ies_tit[sig] += 1
    area_tit[d.get('nomeAreaTitulacao')] += 1; ano_tit[d.get('anoTitulacao')] += 1
    if 'UPE' in (d.get('siglaIesTitulacao') or '') or 'UNIVERSIDADE DE PERNAMBUCO' in (d.get('nomeIesTitulacao') or '').upper(): tit_upe += 1
    # O perfil traz as produções da pessoa em qualquer instituição; aqui contam só as registradas na UPE (siglas UPE e FESP/UPE).
    prod_pessoa[min(sum(1 for x in (d.get('producoes') or []) if (x.get('siglaIes') or '') in SIGLAS_UPE), 100)] += 1
    for a, vs in d['vinculos_por_ano'].items():
        a = int(a)
        for x in vs or []:
            if x.get('idIes') != 5133 or x.get('tipoVinculo') not in PROPRIOS: continue
            n_vinc += 1; t = x['tipoVinculo']; pessoas_ano[a][t].add(pid)
            idp = x.get('idPrograma'); prog_nome.setdefault(idp, x.get('nomePrograma')); pp = prog_pessoas[idp][a]
            pp[t].add(pid)
            if t == 'Discente':
                sit = x.get('situacaoDiscente'); disc_sit[a][sit].add(pid); pp['sit:' + str(sit)].add(pid)
                if sit == 'MATRICULADO': grau_pessoa[a][pid].add(x.get('grauAcademico'))
                if ano_de(x.get('dataMatricula')) == a: ingress[a].add(pid); pp['ingressante'].add(pid)
            elif t == 'Docente':
                cats = x.get('categorias') or []; cat = (cats[0].get('tipoCategoria') if cats else None) or 'SEM CATEGORIA'
                doc_vals[a][pid]['cat'].add(cat); doc_vals[a][pid]['reg'].add(x.get('tipoRegimeTrabalho')); doc_vals[a][pid]['vinc'].add(x.get('tipoVinculoIes')); pp['cat:' + cat].add(pid)
            elif t == 'Egresso': egr_ano[x.get('anoEgresso')].add(pid)
            elif t == 'Pós-doc': origem_pd[x.get('nomePaisIesOrigem')] += 1

# Docente com vínculos em mais de um programa pode ter categoria, regime ou vínculo diferentes em cada um.
# Cada gráfico de docentes conta a pessoa uma vez, pelo valor de maior precedência, para somar os docentes distintos.
PRECEDENCIA = {'grau': ['Doutorado Profissional', 'Doutorado', 'Mestrado Profissional', 'Mestrado'],
               'cat': ['PERMANENTE', 'COLABORADOR', 'VISITANTE'],
               'reg': ['Dedicação Exclusiva', 'Integral', 'Parcial'],
               'vinc': ['Servidor Público', 'Colaborador']}
def principal(valores, ordem):
    for v in ordem:
        if v in valores: return v
    return sorted(valores, key=str)[0]
for a, por_pessoa in grau_pessoa.items():   # quem mudou de nível no ano conta uma vez, no nível mais alto
    for pid, graus in por_pessoa.items(): disc_grau[a][principal(graus, PRECEDENCIA['grau'])].add(pid)
for a, por_pessoa in doc_vals.items():
    for pid, dims in por_pessoa.items():
        doc_cat[a][principal(dims['cat'], PRECEDENCIA['cat'])].add(pid)
        doc_reg[a][principal(dims['reg'], PRECEDENCIA['reg'])].add(pid)
        doc_vinc[a][principal(dims['vinc'], PRECEDENCIA['vinc'])].add(pid)

# ---------- 2. listas da UPE por ano ----------
listas = {a: json.load(open(P6 / 'instituicao' / f'listas_{a}.json', encoding='utf-8')) for a in ANOS if (P6 / 'instituicao' / f'listas_{a}.json').exists()}
inst = {}
for a in ANOS:
    p = P6 / 'instituicao' / f'{a}.json'
    if p.exists():
        for u, v in json.load(open(p, encoding='utf-8'))['respostas'].items():
            if u.rstrip('/').endswith(f'/ies/5133?ano={a}') and isinstance(v, dict): inst[a] = v
cap_disc = C.defaultdict(C.Counter); cap_ing = C.Counter()
for r in ler_csv('discentes_por_programa.csv'):
    cap_disc[int(r['ano'])][r['situacao']] += int(r['discentes']); cap_ing[int(r['ano'])] += int(r['ingressantes'] or 0)
cap_doc = {int(r['ano']): int(r['pessoas_unicas']) for r in ler_csv('docentes_pessoas_por_ano.csv')}
bolsas = C.defaultdict(C.Counter)
for r in ler_csv('bolsas_por_programa.csv'): bolsas[int(r['ano'])][r['nivel']] += int(r['bolsas'])
custeio = C.defaultdict(C.Counter)
for r in ler_csv('custeio_por_programa.csv'): custeio[int(r['ano'])][r['fomento']] += float(r['valor_concedido_reais'])
geo = {}
gp = RAIZ / '03-geocapes' / 'discentes_upe.json'
if gp.exists(): geo = {g['Ano']: g for g in json.load(open(gp, encoding='utf-8'))}

anual = {}
for a in ANOS:
    L = listas.get(a, {}); prod = L.get('producoes', []); proj = L.get('projetos_pesquisa', []); tes = [t for t in L.get('teses_dissertacoes', []) if '_erro_item' not in t]
    g = geo.get(a); gm = sum(v for k, v in g.items() if k.endswith('Matriculado')) if g else None
    gt = sum(v for k, v in g.items() if k.endswith('Titulado')) if g else None
    anual[a] = {
        'ano': a, 'fechado': bool(prod or tes),
        'pessoas_distintas': len(set().union(*pessoas_ano[a].values())) if pessoas_ano[a] else 0,
        'vinculos': {TIPOS[t]: len(pessoas_ano[a].get(t, ())) for t in TIPOS},
        'discentes': {'por_situacao': {str(k): len(v) for k, v in sorted(disc_sit[a].items(), key=lambda kv: str(kv[0]))},
                      'matriculados_por_grau': {str(k): len(v) for k, v in disc_grau[a].items()}, 'ingressantes_perfil': len(ingress[a])},
        'docentes': {'por_categoria': {k: len(v) for k, v in doc_cat[a].items()}, 'por_regime': {str(k): len(v) for k, v in doc_reg[a].items()},
                     'por_vinculo_ies': {str(k): len(v) for k, v in doc_vinc[a].items()}},
        'egressos_no_ano': len(egr_ano.get(a, ())),
        'programas': len(L.get('programas', [])),
        'producao': {'total': len(prod), 'por_tipo': dict(C.Counter(r.get('nomeSubTipoProducao') for r in prod).most_common()),
                     'por_grupo': dict(C.Counter(r.get('nomeTipoProducao') for r in prod).most_common())},
        'projetos_pesquisa': {'total': len(proj), 'por_natureza': dict(C.Counter(r.get('nomeNaturezaProjeto') for r in proj).most_common())},
        'teses_dissertacoes': {'total': len(tes), 'por_tipo': dict(C.Counter(t.get('nomeSubTipoProducao') for t in tes).most_common())},
        'externo_capes': {'matriculados': cap_disc[a].get('MATRICULADO'), 'titulados': cap_disc[a].get('TITULADO'), 'ingressantes': cap_ing.get(a) or None,
                          'docentes_unicos': cap_doc.get(a), 'geocapes_matriculados': gm, 'geocapes_titulados': gt},
        'bolsas_por_nivel': dict(bolsas.get(a, {})) or None, 'custeio_por_fomento_reais': {k: round(v, 2) for k, v in custeio.get(a, {}).items()} or None,
        'instituicao': ({k: inst[a].get('observatorio', {}).get(k) for k in ('contatoDirigente', 'dataHomologacao', 'endLogradouro', 'endBairro', 'municipio')} if a in inst else None)}
if C_ANUAL:   # incremental: anos fora do alvo vêm do painel já gravado; referências externas (CSV da CAPES, Geocapes) são sempre refeitas
    for a in ANOS:
        ant = C_ANUAL['series'].get(str(a))
        if a not in ALVO and ant:
            for k in ('externo_capes', 'bolsas_por_nivel', 'custeio_por_fomento_reais'): ant[k] = anual[a][k]
            anual[a] = ant
(OUT / 'anual.json').write_text(json.dumps({'ano_base': ANOS, 'series': anual}, ensure_ascii=False, indent=1), encoding='utf-8')

# ---------- 3. programas ----------
progs = {}
for a in ANOS:
    for p in listas.get(a, {}).get('programas', []):
        e = progs.setdefault(p['idPrograma'], {'idPrograma': p['idPrograma'], 'codigo': p.get('codigo'), 'nome': p['nome'], 'anos': {}})
        e['grau'] = p.get('grau'); e['modalidade'] = p.get('modalidade'); e['grande_area'] = p.get('nomeGrandeAreaConhecimento'); e['area_avaliacao'] = p.get('nomeAreaAvaliacao')
        e['em_rede'] = bool(p.get('programaEmRede')); e['situacao'] = p.get('situacao')
        e['anos'][a] = {'conceito': p.get('conceito')}
nome2id = {norm(e['nome']): i for i, e in progs.items()}
for i, n in prog_nome.items():
    if i in progs: nome2id.setdefault(norm(n), i)
for a, L in listas.items():
    for chave, lista in (('producoes', L.get('producoes', [])), ('projetos', L.get('projetos_pesquisa', [])), ('teses', [t for t in L.get('teses_dissertacoes', []) if '_erro_item' not in t])):
        for r in lista:
            i = nome2id.get(norm(r.get('nomePrograma')))
            if i in progs: progs[i]['anos'].setdefault(a, {})[chave] = progs[i]['anos'].get(a, {}).get(chave, 0) + 1
if C_PROG:   # incremental: só há a lista de programas do(s) ano(s)-alvo; programa com vínculo no ano mas fora dessa lista não pode perder o ano
    for e in C_PROG['programas']:
        if e['idPrograma'] in prog_pessoas and e['idPrograma'] not in progs:
            progs[e['idPrograma']] = {**{k: v for k, v in e.items() if k != 'anos'}, 'anos': {}}
for i, e in progs.items():
    for a, pp in prog_pessoas.get(i, {}).items():
        d = e['anos'].setdefault(a, {})
        d['docentes'] = len(pp.get('Docente', ())); d['discentes'] = len(pp.get('Discente', ())); d['egressos'] = len(pp.get('Egresso', ()))
        d['matriculados'] = len(pp.get('sit:MATRICULADO', ())); d['titulados'] = len(pp.get('sit:TITULADO', ())); d['ingressantes'] = len(pp.get('ingressante', ()))
        d['docentes_por_categoria'] = {k[4:]: len(v) for k, v in pp.items() if k.startswith('cat:')}
    e['anos'] = {str(a): e['anos'][a] for a in sorted(e['anos'])}
# ---------- 3b. complemento da API aberta da Sucupira (02-sucupira-api): cursos, áreas, linhas e disciplinas por programa ----------
# Só agregados e nomes de estrutura acadêmica; ficam de fora coordenador, e-mail, telefone e endereço.
# Se a pasta não existir (ex.: Actions), os campos já gravados em painel/programas.json são mantidos pelo modo incremental.
API = RAIZ / '02-sucupira-api'
def _json(p):
    try: return json.loads(p.read_text(encoding='utf-8'))
    except Exception: return None
# campus da UPE com cadastro próprio no Observatório (UPE-Petrolina, id 1146537): os programas dele já vêm na lista da UPE (5133); aqui só marcamos o campus
_pet = _json(API / 'programas' / 'programas_petrolina.json'); _pet = (_pet.get('data', _pet) if isinstance(_pet, dict) else _pet) or []
_pet_ies = _json(API / 'instituicao' / 'upe-petrolina_observatorio.json'); _pet_ies = (_pet_ies or {}).get('observatorio') or _pet_ies or {}
CAMPI = [{k: _pet_ies.get(k) for k in ('idIes', 'sigla', 'nome', 'municipio', 'categoriaAdministrativa')}] if _pet_ies else (C_PROG or {}).get('campi', [])
for e in progs.values():
    if e['idPrograma'] in {p.get('idPrograma') for p in _pet}: e['campus'] = 'UPE-Petrolina'
n_det = n_disc = 0
for i, e in progs.items():
    det = _json(API / 'programas-detalhe' / f'{i}.json')
    if det:
        o = det.get('online') or {}
        e['ano_inicio'] = o.get('anoInicio'); e['regime_letivo'] = o.get('regimeLetivo'); e['modalidade_ensino'] = det.get('nomeModalidadeEnsino')
        e['cursos'] = [{k: c.get(k) for k in ('grau', 'conceito', 'situacao', 'dataInicio', 'cargaHorariaCredito', 'creditoDisciplina', 'creditoTcc')} for c in (o.get('cursos') or [])]
        e['areas_concentracao'] = [a.get('nome') for a in (o.get('areasConcentracao') or [])]
        e['linhas_pesquisa'] = [l.get('nome') for l in (o.get('linhasPesquisa') or [])]
        n_det += 1
    atos = _json(API / 'atos-normativos' / f'{i}.json')
    if isinstance(atos, list):
        def _d(x):
            m = re.match(r'(\d{2})/(\d{2})/(\d{4})', x.get('dataPublicacaoPortaria') or '')
            return f'{m.group(3)}-{m.group(2)}-{m.group(1)}' if m else ''
        e['atos_normativos'] = sorted(({'data': _d(x), 'grau': x.get('grauAcademico'), 'assunto': x.get('assuntoNormativo'), 'tipo': x.get('tipoAssuntoNormativo'), 'numero': x.get('numeroPortaria'), 'url': x.get('urlPortaria') or None, 'descricao': x.get('descricao') or None} for x in atos), key=lambda r: (r['data'], r['grau'] or ''))
    for f in sorted(API.glob(f'disciplinas/{i}_*.json')):
        ano_d = re.search(r'_(\d{4})\.json$', f.name); L = _json(f); L = L.get('data', L) if isinstance(L, dict) else L
        if not ano_d or not isinstance(L, list): continue
        def cred(x):
            try: return int(x.get('creditoDisciplina') or 0)
            except Exception: return 0
        e.setdefault('disciplinas', {})[ano_d.group(1)] = {
            'total': len(L), 'creditos': sum(cred(x) for x in L),
            'por_tipo': dict(C.Counter((x.get('tipoDisciplina') or '(sem informação)') for x in L)),
            'por_grau': dict(C.Counter((x.get('graus') or '(sem informação)') for x in L)),
            'por_area_concentracao': dict(C.Counter((x.get('nomeAreaConcentracao') or '(sem informação)') for x in L))}
        n_disc += 1
if C_PROG:    # incremental: junta os anos recalculados ao que já estava gravado
    antigos = {e['idPrograma']: e for e in C_PROG['programas']}
    for i, e in progs.items():
        m = antigos.setdefault(i, {**e, 'anos': {}})
        m.update({k: v for k, v in e.items() if k != 'anos'})
        for ya, v in e['anos'].items():
            if int(ya) in ALVO: m['anos'][ya] = v
    for i, m in antigos.items():
        for a in ALVO:
            if i not in progs or str(a) not in progs[i]['anos']: m['anos'].pop(str(a), None)
        m['anos'] = {k: m['anos'][k] for k in sorted(m['anos'], key=int)}
    progs = {i: m for i, m in antigos.items() if m['anos']}
(OUT / 'programas.json').write_text(json.dumps({'campi': CAMPI, 'programas': sorted(progs.values(), key=lambda e: e['nome'])}, ensure_ascii=False, indent=1), encoding='utf-8')

# ---------- 4. pessoas (agregado) ----------
if not C_PESS: (OUT / 'pessoas.json').write_text(json.dumps({
    'pessoas_distintas': len(todas), 'perfis_coletados': n_perfis, 'vinculos_com_a_upe': n_vinc, 'com_titulacao_na_upe': tit_upe,
    'nacionalidade': top(nacion, 12), 'grau_titulacao': top(grau_tit), 'ies_titulacao': top(ies_tit, 25), 'area_titulacao': top(area_tit, 25),
    'ano_titulacao': {str(k): v for k, v in sorted(ano_tit.items(), key=lambda kv: str(kv[0]))},
    'egressos_por_ano_de_egresso': {str(k): len(v) for k, v in sorted(egr_ano.items(), key=lambda kv: str(kv[0]))},
    'posdoc_pais_de_origem': top(origem_pd, 10),
    'distribuicao_producoes_por_pessoa': {str(k): v for k, v in sorted(prod_pessoa.items())},
    'nota': 'Sem nomes nem identificadores. Contagens de pessoas distintas por categoria, só de quem tem vínculo próprio com a UPE (docente, discente, egresso ou pós-doc); participantes externos, de outras instituições, ficam de fora.'}, ensure_ascii=False, indent=1), encoding='utf-8')

# ---------- 5. qualidade ----------
dif = []
for a in ANOS:
    A = anual[a]; ec = A['externo_capes']
    for rot, meu, ref in (('matriculados', A['discentes']['por_situacao'].get('MATRICULADO'), ec['matriculados']), ('titulados', A['discentes']['por_situacao'].get('TITULADO'), ec['titulados']),
                          ('docentes', A['vinculos']['docentes'], ec['docentes_unicos']), ('teses_dissertacoes_x_titulados', A['teses_dissertacoes']['total'], ec['titulados'])):
        if ref: dif.append({'ano': a, 'indicador': rot, 'observatorio': meu, 'capes': ref, 'diferenca': (meu or 0) - ref})
conf = P6 / 'conferencia.md'
(OUT / 'qualidade.json').write_text(json.dumps({
    'gerado_em': time.strftime('%Y-%m-%d %H:%M'), 'comparacoes_com_capes': dif,
    'ressalvas': [(' e '.join(str(a) for a in ANOS if not anual[a]['fechado']) + ' em aberto: só há vínculos (docentes, discentes, pós-doc); sem produção, projeto, tese, egresso nem participante externo até a CAPES fechar o ano (costuma ser por volta de dezembro).') if any(not anual[a]['fechado'] for a in ANOS) else 'Todos os anos estão fechados.',
                  'Perfis: foram abertos só os anos em que a pessoa aparece na lista da UPE (filtro id-ies 5133); vínculos em outras instituições não entram.',
                  'Produções e teses por programa casam pelo nome do programa (sem id); programas renomeados podem ficar de fora.',
                  'Registros que a API não devolveu (erro 500) ficam de fora das listas; os totais de teses diferem de 1 a 3 registros da CAPES.',
                  'Dados do Observatório são autodeclarados pelas IES na coleta CAPES e podem ser revistos.'],
    'anos_recalculados_nesta_execucao': ALVO or 'todos', 'pessoas_json': 'refeito só na coleta completa' if C_PESS else 'refeito nesta execução',
    'fontes': ['Observatório da Pós-Graduação (Sucupira): https://sucupira.capes.gov.br/observatorio', 'CAPES Dados Abertos (05-upe-totais)', 'Geocapes (03-geocapes)'],
    'conferencia_detalhada': str(conf.relative_to(RAIZ)) if conf.exists() else None}, ensure_ascii=False, indent=1), encoding='utf-8')
print('ok:', {p.name: p.stat().st_size for p in OUT.glob('*.json')})
