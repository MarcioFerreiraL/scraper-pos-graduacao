"""Gera painel/apresentacao.html (um arquivo só, dados embutidos) a partir de painel/*.json. Rode antes scripts/gerar_painel.py."""
import os, json, pathlib
R = pathlib.Path(os.environ.get('DADOS_POS') or pathlib.Path.cwd() / 'dados').resolve(); P = R / 'painel'  # dataset: DADOS_POS (padrão ./dados)
dados = {k: json.load(open(P / f'{k}.json', encoding='utf-8')) for k in ('anual', 'programas', 'pessoas', 'qualidade')}
html = (pathlib.Path(__file__).resolve().parent / 'apresentacao_modelo.html').read_text(encoding='utf-8').replace('/*DADOS*/null', json.dumps(dados, ensure_ascii=False).replace('</', '<\\/'))
(P / 'apresentacao.html').write_text(html, encoding='utf-8'); print('ok', len(html) // 1024, 'KB')
