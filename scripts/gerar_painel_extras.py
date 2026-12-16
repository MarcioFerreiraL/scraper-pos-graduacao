"""Campos públicos que o gerar_painel.py não leva, agora também no painel. SÓ AGREGADOS e dados institucionais públicos.
Nunca entram: CPF, documento, nome de discente, docente ou bolsista, data de nascimento, orientador, Lattes, ORCID, id de pessoa.

Saídas em painel/ (cada uma só é refeita se a fonte dela existe, senão o arquivo já gravado fica como está):
  capes.json           todas as tabelas de 05-upe-totais (CAPES Dados Abertos) + totais da UPE por dimensão
  geocapes.json        todas as tabelas do Geocapes da UPE (discentes, docentes, programas e bolsas)
  programas_extra.json por programa: contato, áreas, linhas, cursos, instituições e lista de disciplinas (API da Sucupira)
  pessoas_extra.json   por ano e geral: vínculo, carga horária, tempo na IES, admissões e saídas, orientação, pós-doc e externos
  listas/AAAA.json     produções, projetos e teses/dissertações do ano (título, tipo, programa), sem autores nem responsáveis
Uso: python3 scripts/gerar_painel_extras.py     (só biblioteca padrão; ANOS_ALVO=2025 refaz só esse ano nas fontes por ano)"""
import os, re, csv, json, glob, collections as C, pathlib

RAIZ = pathlib.Path(os.environ.get('DADOS_POS') or pathlib.Path.cwd() / 'dados').resolve()
P6 = RAIZ / '06-perfis-upe'; API = RAIZ / '02-sucupira-api'; OUT = RAIZ / 'painel'; OUT.mkdir(exist_ok=True)
ALVO = sorted({int(x) for x in os.environ.get('ANOS_ALVO', '').replace(' ', '').split(',') if x})
PROPRIOS = {'Docente', 'Discente', 'Egresso', 'Pós-doc'}
IES = 5133


def gravar(caminho, dados, indent=None):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=indent, separators=None if indent else (',', ':')), encoding='utf-8')
    print('ok', caminho.relative_to(OUT), f'{caminho.stat().st_size / 1024:.0f} KB')


def lido(caminho):
    try: return json.loads(caminho.read_text(encoding='utf-8'))
    except Exception: return None


def ano_de(s):
    try: return int(str(s)[:4])
    except Exception: return None


def num(v):
    try: return int(v)
    except Exception:
        try: return float(v)
        except Exception: return v


# ---------- 1. capes.json (CAPES Dados Abertos, já agregados em 05-upe-totais) ----------
T5 = RAIZ / '05-upe-totais'
if T5.exists():
    tabelas = {}
    for f in sorted(T5.glob('*.csv')):
        with open(f, encoding='utf-8', newline='') as fh:
            linhas = list(csv.reader(fh))
        if linhas: tabelas[f.stem] = {'colunas': linhas[0], 'linhas': [[num(c) if re.fullmatch(r'-?\d+(\.\d+)?', c) and not c.startswith('0') else c for c in l] for l in linhas[1:]]}
    totais = {}
    for nome, rotulo_pessoas in (('discentes_perfil', 'pessoas'), ('docentes_perfil', 'pessoas')):
        t = tabelas.get(nome)
        if not t: continue
        col = {c: i for i, c in enumerate(t['colunas'])}
        agg = C.defaultdict(lambda: C.defaultdict(C.Counter))
        for l in t['linhas']:
            if nome == 'discentes_perfil' and l[col['situacao']] != 'MATRICULADO' and l[col['dimensao']] != 'tempo_titulacao': continue
            agg[l[col['ano']]][l[col['dimensao']]][l[col['valor']]] += l[col[rotulo_pessoas]]
        u = tabelas.get(nome + '_upe')   # cada pessoa uma vez em todos os programas: substitui as dimensões que ele traz
        if u:
            cu = {c: i for i, c in enumerate(u['colunas'])}
            novo = C.defaultdict(lambda: C.defaultdict(C.Counter))
            for l in u['linhas']: novo[l[cu['ano']]][l[cu['dimensao']]][l[cu['valor']]] += l[cu['pessoas']]
            for ano, dims in novo.items():
                for dim, cont in dims.items(): agg[ano][dim] = cont
        totais[nome] = {str(a): {d: dict(v.most_common()) for d, v in sorted(dims.items())} for a, dims in sorted(agg.items())}
    gravar(OUT / 'capes.json', {
        'fonte': 'CAPES Dados Abertos (Plataforma Sucupira), só linhas da UPE, agregadas por 01-capes-dados-abertos -> scripts/agregar.py',
        'nota': 'tabelas[nome] = {colunas, linhas}. As tabelas por programa contam por programa (uma pessoa em dois programas conta nos dois); os totais abaixo vêm de *_perfil_upe e contam cada pessoa uma vez na UPE. Discentes: totais só de matriculados (e do tempo de titulação dos titulados). Sem nomes, documentos nem datas de nascimento.',
        'tabelas': tabelas, 'totais_upe': totais})

# ---------- 2. geocapes.json ----------
G = RAIZ / '03-geocapes'
if G.exists():
    g = dict((lido(OUT / 'geocapes.json') or {}).get('tabelas', {}))   # no Actions só alguns arquivos existem: o resto do painel já gravado fica
    for f in sorted(G.glob('*_upe.json')):
        d = lido(f)
        if d: g[f.stem.replace('_upe', '')] = d
    if g: gravar(OUT / 'geocapes.json', {'fonte': 'Geocapes (CAPES), linhas da UPE', 'tabelas': g})

# ---------- 3. programas_extra.json (API aberta da Sucupira) ----------
if (API / 'programas-detalhe').exists():
    prog = {}
    for f in sorted((API / 'programas-detalhe').glob('*.json')):
        d = lido(f)
        if not d: continue
        o = d.get('online') or {}; i = d.get('idPrograma')
        e = {k: o.get(k) for k in ('nomeIngles', 'anoInicio', 'regimeLetivo', 'dataHomologacao', 'nomeCoordenador', 'contatoEmail', 'contatoUrl', 'telDdd', 'telNumero', 'telRamal',
                                    'endLogradouro', 'endNumero', 'endComplemento', 'endBairro', 'endMunicipio', 'siglaUf', 'nomeUf', 'nomeRegiao', 'endCep')}
        e = {k: (None if isinstance(v, str) and v.strip() in ('', 'None', '00') else v.strip() if isinstance(v, str) else v) for k, v in e.items()}
        e.update({k: d.get(k) for k in ('nomeAreaConhecimento', 'nomeGrandeAreaConhecimento', 'nomeAreaAvaliacao', 'nomeModalidadeEnsino', 'modalidade', 'conceito', 'situacao', 'grau', 'programaEmRede')})
        e['cursos'] = [{k: v for k, v in c.items() if k != 'areasConcentracao'} for c in (o.get('cursos') or [])]
        e['areas_concentracao'] = [{'nome': a.get('nome'), 'inicio': a.get('inicio'), 'fim': a.get('fim'), 'linhas': [l.get('nome') for l in a.get('linhasPesquisa') or []]} for a in (o.get('areasConcentracao') or [])]
        e['linhas_pesquisa'] = [{'nome': l.get('nome'), 'area': l.get('nomeAreaConcentracao'), 'inicio': l.get('inicio'), 'fim': l.get('fim')} for l in (o.get('linhasPesquisa') or [])]
        e['instituicoes'] = [{k: v for k, v in x.items() if not k.startswith('id')} for x in (o.get('instituicoes') or [])]
        disc = {}
        for fd in sorted(API.glob(f'disciplinas/{i}_*.json')):
            ano = re.search(r'_(\d{4})\.json$', fd.name); L = lido(fd); L = L.get('data', L) if isinstance(L, dict) else L
            if ano and isinstance(L, list):
                disc[ano.group(1)] = [{'nome': x.get('nomeDisciplina'), 'tipo': x.get('tipoDisciplina'), 'graus': x.get('graus'), 'area_concentracao': x.get('nomeAreaConcentracao'),
                                       'creditos': x.get('creditoDisciplina')} for x in L]
        e['disciplinas'] = disc
        prog[str(i)] = e
    gravar(OUT / 'programas_extra.json', {'fonte': 'API aberta da Sucupira (observatorio/online), cadastro público dos programas; coordenador e contatos são os institucionais divulgados pela CAPES',
                                           'programas': prog})

# ---------- 4. listas por ano: produções, projetos e teses ----------
def limpa(x, campos):
    return {k: x.get(k) for k in campos}


if (P6 / 'instituicao').exists():
    for f in sorted((P6 / 'instituicao').glob('listas_*.json')):
        a = int(re.search(r'(\d{4})', f.name).group(1))
        if ALVO and a not in ALVO: continue
        L = lido(f) or {}
        prods = [{'id': p.get('id'), 'titulo': p.get('nomeProducao'), 'grupo': p.get('nomeTipoProducao'), 'tipo': p.get('nomeSubTipoProducao'), 'data': (p.get('dataPublicacao') or '')[:10] or None,
                  'programa': p.get('nomePrograma'), 'n_autores': len(p.get('autores') or [])} for p in L.get('producoes', []) if '_erro_item' not in p]
        proj = [{'id': p.get('id'), 'titulo': p.get('nomeProjeto'), 'natureza': p.get('nomeNaturezaProjeto'), 'area_concentracao': p.get('nomeAreaConcentracao'),
                 'linha_pesquisa': p.get('nomeLinhaPesquisa'), 'programa': p.get('nomePrograma')} for p in L.get('projetos_pesquisa', []) if '_erro_item' not in p]
        teses = [{'id': p.get('id'), 'titulo': p.get('nomeProducao'), 'grupo': p.get('nomeTipoProducao'), 'tipo': p.get('nomeSubTipoProducao'), 'data': (p.get('dataPublicacao') or '')[:10] or None,
                  'programa': p.get('nomePrograma'), 'origem': p.get('origem')} for p in L.get('teses_dissertacoes', []) if '_erro_item' not in p]
        gravar(OUT / 'listas' / f'{a}.json', {'ano': a, 'producoes': prods, 'projetos_pesquisa': proj, 'teses_dissertacoes': teses,
                                              'nota': 'Só título, tipo, programa e datas. Sem autores, orientadores nem responsáveis pelos projetos.'})

# ---------- 5. pessoas_extra.json (perfis do Observatório, só contagens) ----------
def faixa(v, cortes, un=''):
    try: v = float(v)
    except (TypeError, ValueError): return '(sem informação)'
    ant = None
    for c in cortes:
        if v <= c: return f'até {c}{un}' if ant is None else f'{ant + 1} a {c}{un}'
        ant = c
    return f'mais de {cortes[-1]}{un}'


def meses(i, f):
    a, b = str(i or '')[:10], str(f or '')[:10]
    try: return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])
    except Exception: return None


if (P6 / 'detalhes').exists():
    ant = lido(OUT / 'pessoas_extra.json') or {}
    por_ano = ant.get('por_ano', {}) if ALVO else {}
    novo = C.defaultdict(lambda: C.defaultdict(C.Counter))
    geral = C.defaultdict(C.Counter); n_perfis = 0
    for f in glob.glob(str(P6 / 'detalhes' / '*.json')):
        d = json.load(open(f, encoding='utf-8'))
        if not any(x.get('idIes') == IES and x.get('tipoVinculo') in PROPRIOS for vs in d['vinculos_por_ano'].values() for x in vs or []): continue   # só participante externo: outra instituição
        n_perfis += 1
        ident = d.get('identificadores') or {}
        for k in ('orcid', 'lattes', 'scopus', 'researcherid'): geral['com_identificador_' + k][bool(ident.get(k))] += 1
        geral['anos_de_atuacao'][faixa(len(d.get('anos_disponiveis') or []), [1, 2, 3, 5, 8, 12], ' anos')] += 1
        for a, vs in d['vinculos_por_ano'].items():
            a = int(a)
            if ALVO and a not in ALVO: continue
            for x in vs or []:
                if x.get('idIes') != IES: continue
                t = x.get('tipoVinculo'); N = novo[a]
                if t not in PROPRIOS: continue
                if t == 'Docente':
                    N['docente_carga_horaria_ies'][faixa(x.get('cargaHorariaVinculoIes'), [10, 20, 30, 40], 'h')] += 1
                    ini, fim = ano_de(x.get('inicioVinculoIes')), ano_de(x.get('fimVinculoIes'))
                    N['docente_tempo_na_ies'][faixa(a - ini if ini else None, [2, 5, 10, 20], ' anos')] += 1
                    if ini == a: N['docente_admitidos_no_ano']['total'] += 1
                    if fim == a: N['docente_saidas_no_ano']['total'] += 1
                    q = x.get('quantitativoDocente') or {}
                    for k, v in q.items():
                        if isinstance(v, (int, float)) and v: N['docente_atividades_quantitativo'][k] += v
                    for c in x.get('categorias') or []:
                        N['docente_carga_horaria_programa'][faixa(c.get('cargaHorariaPrograma'), [10, 20, 30, 40], 'h')] += 1
                elif t == 'Discente':
                    N['discente_por_curso'][x.get('nomeCurso') or '(sem informação)'] += 1
                    ori = x.get('orientacao') or []
                    N['discente_orientadores'][faixa(len(ori), [0, 1, 2], '')] += 1
                    N['discente_com_orientador_principal'][any(o.get('principal') for o in ori)] += 1
                    N['discente_ano_matricula'][str(ano_de(x.get('dataMatricula')) or '(sem informação)')] += 1
                elif t == 'Pós-doc':
                    N['posdoc_duracao_meses'][faixa(meses(x.get('inicio'), x.get('fim')), [6, 12, 24, 36], ' meses')] += 1
                    N['posdoc_ano_inicio'][str(ano_de(x.get('inicio')) or '(sem informação)')] += 1
                elif t == 'Egresso':
                    N['egresso_por_grau'][x.get('grauAcademico') or '(sem informação)'] += 1
    for a, dims in novo.items():
        por_ano[str(a)] = {d: {str(k): v for k, v in c.items()} for d, c in sorted(dims.items())}
    saida = {'nota': 'Contagens agregadas dos perfis do Observatório (vínculos com a UPE). Sem nomes, ids, Lattes, ORCID nem datas de nascimento.',
             'por_ano': dict(sorted(por_ano.items()))}
    if not ALVO or 'geral' not in ant:
        saida['geral'] = {'perfis': n_perfis, **{k: {str(a): b for a, b in c.items()} for k, c in sorted(geral.items())}}
    else:
        saida['geral'] = ant['geral']
    gravar(OUT / 'pessoas_extra.json', saida, indent=1)
