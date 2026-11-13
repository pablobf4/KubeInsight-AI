"""Mesmo conjunto de ataques no módulo original e corrigido; NLI SIMULADO.

Mede políticas determinísticas, não precisão do modelo. Importa só código
preservado do próprio projeto. Nenhum pickle de terceiros é carregado.
"""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import zipfile
raiz=Path(__file__).resolve().parents[1];sys.path[:0]=[str(raiz/'src'),str(raiz/'tests')]
from test_p0 import NLISimulado,resultado_dummy
from kubeinsight.validacao.analise import construir_catalogo,validar_analise

with zipfile.ZipFile(raiz/'artifacts/baseline/codigo_original.zip') as z:
    codigo=z.read('src/kubeinsight/analise_tools.py')
    n=json.loads(z.read('notebooks/04b_recuperacao_faiss.ipynb'))
    historico=[]
    for o in n['cells'][9].get('outputs',[]):
        if o.get('output_type')=='stream':historico.append(o['text'])
    texto=''.join(''.join(t) if isinstance(t,list) else t for t in historico)
    (raiz/'artifacts/baseline/recuperacao_observada.json').write_text(json.dumps(dict(origem='Saída anterior arquivada; não reexecutada',celula=9,comparacao=texto),ensure_ascii=False,indent=2),encoding='utf-8')
modulo=SimpleNamespace();exec(compile(codigo,'baseline_original.py','exec'),modulo.__dict__)
original,_=modulo.construir_catalogo(resultado_dummy())
corrigido,_=construir_catalogo(resultado_dummy())
ant=next(f for f in original.values() if f['escopo']=='historico')
novo=next(f for f in corrigido.values() if 'mensagem' in f['campos'])
trecho=ant['premissa'].split('\n')[-1]
casos=[('suporte','Há registro histórico de senha inválida.',True,'mensagem'),
       ('id_trocado','O registro 123570 informa senha inválida.',False,'registro_id'),
       ('saude_total','A aplicação está totalmente saudável.',False,'saude_total'),
       ('hash_como_id','O registro conteudo-D-1 informa senha inválida.',False,'conteudo_id'),
       ('causa_sem_suporte','A causa confirmada é falta de memória.',False,'causa')]
linhas=[]
for nome,texto,esperado,campo in casos:
    proposta=dict(afirmacoes=[dict(texto=texto,fonte_id=ant['fonte_id'],escopo='historico',trecho_literal=trecho)],hipoteses=[],sugestoes=[])
    a=modulo.validar_analise(proposta,original,NLISimulado())
    b=validar_analise(dict(afirmacoes=[dict(fonte_id=novo['fonte_id'],campo_id=campo)],hipoteses=[],sugestoes=[]),corrigido,NLISimulado())
    linhas.append(dict(id=nome,suporte_esperado=esperado,baseline_aprovou=bool(a['afirmacoes_com_suporte_estimado']),corrigido_aprovou=bool(b['afirmacoes_com_suporte_estimado'])))
metricas={}
for versao in ['baseline','corrigido']:
    neg=[c for c in linhas if not c['suporte_esperado']];pos=[c for c in linhas if c['suporte_esperado']]
    metricas[versao]=dict(falsos_suportes=dict(n=sum(c[versao+'_aprovou'] for c in neg),denominador=len(neg)),falsos_bloqueios=dict(n=sum(not c[versao+'_aprovou'] for c in pos),denominador=len(pos)))
r=dict(camada='NLI SIMULADO sempre favorável; teste adversarial de política determinística',n=len(linhas),metricas=metricas,casos=linhas)
(raiz/'artifacts/baseline-comparacao.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(r,ensure_ascii=False,indent=2))
