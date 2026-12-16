"""Lê a planilha "Acompanhamento de bolsas" da PROPEGI e grava SÓ AGREGADOS em painel/bolsas.json (sem nomes nem CPF).
Entrada: um arquivo .xlsx (Google Sheets: Arquivo > Fazer download > Microsoft Excel) ou uma pasta com um .csv por aba.
         Abas usadas: MESTRADO, DOUTORADO, MESTRADO Cancelados, DOUTORADO Cancelados. A aba "Resumo dos dados" é ignorada
         (as fórmulas dela estão quebradas com #REF!): os totais são recontados a partir das linhas dos bolsistas.
Saída:   painel/bolsas.json
Uso:     python3 scripts/bolsas_planilha.py [caminho]
         sem argumento, usa $BOLSAS_PLANILHA ou $DADOS_POS/07-bolsas/planilha.xlsx (pasta fora do git)
Só biblioteca padrão. Lê o arquivo local: o acesso à planilha online (privada) não é feito por este script."""
import os, sys, re, csv, json, zipfile, datetime, unicodedata, collections as C, pathlib
import xml.etree.ElementTree as ET

RAIZ = pathlib.Path(os.environ.get('DADOS_POS') or pathlib.Path.cwd() / 'dados').resolve()
OUT = RAIZ / 'painel'
M = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'

def norm(s): return re.sub(r'\s+', ' ', ''.join(c for c in unicodedata.normalize('NFD', str(s or '').upper()) if unicodedata.category(c) != 'Mn')).strip()
def limpa(s): return re.sub(r'\s+', ' ', str(s or '')).strip()

# ---------- leitura ----------
def _indice(ref):   # "AB12" -> 27
    n = 0
    for ch in re.match(r'[A-Z]+', ref).group(0): n = n * 26 + ord(ch) - 64
    return n - 1

def ler_xlsx(caminho):
    z = zipfile.ZipFile(caminho); nomes = set(z.namelist())
    textos = []
    if 'xl/sharedStrings.xml' in nomes:
        for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall(M + 'si'):
            textos.append(''.join(t.text or '' for t in si.iter(M + 't')))
    rels = {r.get('Id'): r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    abas = {}
    for s in ET.fromstring(z.read('xl/workbook.xml')).find(M + 'sheets'):
        alvo = rels[s.get(R + 'id')]
        arq = alvo.lstrip('/') if alvo.startswith('/') else 'xl/' + alvo
        linhas = []
        for row in ET.fromstring(z.read(arq)).iter(M + 'row'):
            cels = {}
            for c in row.findall(M + 'c'):
                t = c.get('t'); v = c.find(M + 'v')
                if t == 'inlineStr': val = ''.join(x.text or '' for x in c.iter(M + 't'))
                elif v is None or v.text is None: continue
                elif t == 's': val = textos[int(v.text)]
                else: val = v.text
                cels[_indice(c.get('r'))] = val
            linhas.append([cels.get(i, '') for i in range(max(cels) + 1)] if cels else [])
        abas[s.get('name')] = linhas
    return abas

def ler_pasta(pasta):
    return {p.stem: list(csv.reader(open(p, encoding='utf-8-sig'))) for p in sorted(pasta.glob('*.csv'))}

# ---------- normalização ----------
def fomento(bruto):
    """Agrupa as grafias do órgão de fomento (a planilha mistura FACEP/FACEPE, CNPQ/CNPq, PIBPG/PIBGP etc.)."""
    n = norm(bruto)
    if not n: return 'Não informado'
    if n.startswith('FACEP'): return 'FACEPE'
    if n.startswith('PIBPG') or n.startswith('PIBGP') or n.startswith('CNPQ PIBPG'): return 'PIBPG-CNPq'
    if n == 'CNPQ': return 'CNPq'
    if n in ('CAPES-DS', 'CAPES-DEMANDA SOCIAL'): return 'CAPES-DS'
    if n.startswith('PROEB'): return 'PROEB'
    if n.startswith('FAP III') or n.startswith('CAPES FAPS'): return 'CAPES-FAP'
    if n.startswith('PDSE'): return 'PDSE'
    if n.startswith('PDPG'): return 'PDPG'
    if n in ('CAPES', 'PFA'): return n
    return limpa(bruto)

ABAS = {'MESTRADO': ('mestrado', 'ativas'), 'DOUTORADO': ('doutorado', 'ativas'),
        'MESTRADO CANCELADOS': ('mestrado', 'canceladas'), 'DOUTORADO CANCELADOS': ('doutorado', 'canceladas')}

def data_serial(v):   # a planilha guarda datas como número de série do Excel (ex.: 46082.0)
    try: return datetime.date(1899, 12, 30) + datetime.timedelta(days=int(float(v)))
    except Exception: return None

def meses_entre(a, b):
    return (b.year - a.year) * 12 + b.month - a.month if a and b else None

def processar(abas):
    por_nome = {norm(k): (k, v) for k, v in abas.items()}
    prog = {}                                           # (nivel, programa normalizado) -> dados
    fom = C.defaultdict(lambda: C.Counter())            # fomento -> nivel -> ativas
    tot = {n: {'ativas': 0, 'canceladas': 0} for n in ('mestrado', 'doutorado')}
    q = {'abas_lidas': [], 'abas_ausentes': [], 'sem_fomento': 0, 'grafias_de_fomento_agrupadas': {}, 'cpf_repetido_nas_ativas': 0}
    graf = C.defaultdict(set); cpfs = C.Counter()
    crono = {}
    for chave, (nivel, situacao) in ABAS.items():
        if chave not in por_nome: q['abas_ausentes'].append(chave); continue
        nome_aba, linhas = por_nome[chave]
        cab = next((i for i, l in enumerate(linhas[:6]) if 'PROGRAMA' in [norm(c) for c in l]), None)
        if cab is None: q['abas_ausentes'].append(chave + ' (sem cabeçalho PROGRAMA)'); continue
        idx = {norm(c): i for i, c in enumerate(linhas[cab]) if norm(c)}
        ip, ifo, ino, icpf = idx.get('PROGRAMA'), idx.get('ORGAO DE FOMENTO'), idx.get('NOME DO BOLSISTA'), idx.get('CPF')
        lidas = 0
        ic, ib, it, io = idx.get('DATA DE INICIO DO CURSO'), idx.get('DATA DE INICIO DA BOLSA'), idx.get('PREVISAO DE TERMINO DA BOLSA'), idx.get('OBSERVACAO')
        cr = crono.setdefault(f'{nivel}_{situacao}', {'inicio_do_curso_por_ano': C.Counter(), 'inicio_da_bolsa_por_ano': C.Counter(), 'termino_previsto_por_mes': C.Counter(),
                                                       'duracao_prevista_em_meses': C.Counter(), 'com_observacao': 0})
        for l in linhas[cab + 1:]:
            pega = lambda i: limpa(l[i]) if i is not None and i < len(l) else ''
            if not pega(ino) or not pega(ip): continue            # linha de bolsista = tem nome e programa
            lidas += 1
            d_c, d_b, d_t = (data_serial(pega(i)) if i is not None else None for i in (ic, ib, it))
            if d_c: cr['inicio_do_curso_por_ano'][str(d_c.year)] += 1
            if d_b: cr['inicio_da_bolsa_por_ano'][str(d_b.year)] += 1
            if d_t: cr['termino_previsto_por_mes'][d_t.strftime('%Y-%m')] += 1
            dur = meses_entre(d_b, d_t)
            if dur is not None: cr['duracao_prevista_em_meses'][str(dur)] += 1
            if io is not None and pega(io): cr['com_observacao'] += 1   # o texto da observação não é guardado (pode citar pessoas)
            p = prog.setdefault((nivel, norm(pega(ip))), {'programa': pega(ip), 'nivel': nivel, 'ativas': 0, 'canceladas': 0, 'por_fomento': C.Counter()})
            p[situacao] += 1; tot[nivel][situacao] += 1
            if situacao == 'ativas':
                f = fomento(pega(ifo)); p['por_fomento'][f] += 1; fom[f][nivel] += 1
                if pega(ifo): graf[f].add(pega(ifo))
                else: q['sem_fomento'] += 1
                if pega(icpf): cpfs[re.sub(r'\D', '', pega(icpf))] += 1
        q['abas_lidas'].append({'aba': nome_aba, 'linhas_de_bolsistas': lidas})
    q['cpf_repetido_nas_ativas'] = sum(1 for c, n in cpfs.items() if c and n > 1)
    q['grafias_de_fomento_agrupadas'] = {k: sorted(v) for k, v in sorted(graf.items()) if len(v) > 1}
    progs = sorted(({**p, 'por_fomento': dict(p['por_fomento'].most_common())} for p in prog.values()), key=lambda e: (e['nivel'], -e['ativas'], e['programa']))
    fomentos = sorted(({'fomento': f, 'mestrado': c['mestrado'], 'doutorado': c['doutorado'], 'total': c['mestrado'] + c['doutorado']} for f, c in fom.items()), key=lambda e: -e['total'])
    crono = {k: {c: (dict(sorted(v.items())) if isinstance(v, C.Counter) else v) for c, v in d.items()} for k, d in sorted(crono.items())}
    return tot, fomentos, progs, q, crono

def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('BOLSAS_PLANILHA') or str(RAIZ / '07-bolsas' / 'planilha.xlsx')
    p = pathlib.Path(arg).expanduser()
    if not p.exists(): sys.exit(f'Planilha não encontrada: {p}\nBaixe a planilha como .xlsx e passe o caminho (ou use $BOLSAS_PLANILHA).')
    abas = ler_pasta(p) if p.is_dir() else ler_xlsx(p)
    tot, fomentos, progs, q, crono = processar(abas)
    if not q['abas_lidas']: sys.exit('Nenhuma aba de bolsistas encontrada (esperado: MESTRADO, DOUTORADO e as de Cancelados).')
    OUT.mkdir(exist_ok=True)
    saida = {'fonte': {'planilha': 'Acompanhamento de bolsas (PROPEGI)', 'arquivo': p.name, 'lido_em': datetime.date.today().isoformat(),
                       'observacao': 'Só agregados. Contagem de linhas com nome de bolsista e programa em cada aba; a aba "Resumo dos dados" da planilha não é usada (fórmulas com #REF!). A planilha não traz ano de referência por linha; o cronograma usa as datas de início do curso, início e término previsto da bolsa. CPF, nome e texto das observações não são guardados.'},
             'totais': tot, 'por_fomento': fomentos, 'por_programa': progs, 'cronograma': crono, 'qualidade': q}
    (OUT / 'bolsas.json').write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"painel/bolsas.json: {sum(t['ativas'] for t in tot.values())} bolsas ativas, {sum(t['canceladas'] for t in tot.values())} canceladas, {len(progs)} programa(s) x nível")
    if q['abas_ausentes']: print('Atenção, abas ausentes:', q['abas_ausentes'])

if __name__ == '__main__': main()
