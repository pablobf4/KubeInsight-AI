"""Dataset e experimento LangSmith reais, só com fixtures DUMMY revisáveis.

Sem chave registra bloqueio e sai sem upload. --llm-real usa modelo remoto com
ferramentas dummy, consumindo tokens; nunca envia logs ou traces de produção.
"""
import argparse
import hashlib
import json
import os
import logging
import sys
from pathlib import Path
from datetime import datetime,timezone
raiz=Path(__file__).resolve().parents[1];sys.path.insert(0,str(raiz/'src'))
from dotenv import load_dotenv
from kubeinsight.infraestrutura.configuracao import Configuracao
from kubeinsight.aplicacao.integrador import Conversa
from kubeinsight.academia.demo import ModeloDemo,criar_ferramentas_demo
from kubeinsight.validacao.analise import VerificadorNLI
from kubeinsight.academia.avaliacao import medir_trajetoria

# [R5.6] Prepara somente o dataset DUMMY, executa o experimento externo autorizado por comando e exporta métricas reais.
def main():
    logging.getLogger('langsmith').setLevel(logging.CRITICAL)
    import torch
    torch.set_num_threads(min(4,os.cpu_count() or 1))
    parser=argparse.ArgumentParser();parser.add_argument('--llm-real',action='store_true');args=parser.parse_args()
    load_dotenv(raiz/'.env');out=raiz/'artifacts/langsmith-status.json';out.parent.mkdir(exist_ok=True)
    if not os.getenv('LANGSMITH_API_KEY'):
        r=dict(status='bloqueado',motivo='LANGSMITH_API_KEY ausente; configure no .env local.',executado_em_utc=datetime.now(timezone.utc).isoformat())
        out.write_text(json.dumps(r,indent=2),encoding='utf-8');print(r['motivo']);return
    from langsmith import Client
    dados=(raiz/'evaluation/trajetorias_v1.json').read_bytes();dataset=json.loads(dados)
    nome='kubeinsight-dummy-'+hashlib.sha256(dados).hexdigest()[:12]
    client=Client(timeout_ms=30000)
    if not client.has_dataset(dataset_name=nome):
        ds=client.create_dataset(dataset_name=nome,description='DUMMY versionado; sem logs reais. Ordem de ferramentas independentes é livre.')
        client.create_examples(dataset_id=ds.id,examples=[dict(inputs={'pergunta':c['pergunta'],'id':c['id']},outputs=c) for c in dataset['casos']])
    config=Configuracao(raiz=raiz,modo='demo');modelo=ModeloDemo();sintese=None
    if args.llm_real:
        if not os.getenv('OPENAI_API_KEY'):raise ValueError('Configure OPENAI_API_KEY localmente para --llm-real.')
        from langchain_openai import ChatOpenAI
        modelo=ChatOpenAI(model=config.modelo,temperature=0,max_retries=0,timeout=30,max_tokens=config.max_output_tokens);sintese=modelo
    nli=VerificadorNLI()
    bot=Conversa(config,criar_ferramentas_demo(),modelo,nli,sintese)
    # [R5.2, R5.6] Executa o mesmo agente por caso e devolve os campos necessários para avaliar resposta e trajetória.
    def alvo(inputs):
        r=bot.invoke(inputs['pergunta'],sessao='langsmith-'+inputs['id'])
        return {k:r.get(k) for k in ('status','resposta','trajetoria','validacao','modo')}
    # [R5.6] Compara chamadas e argumentos com o caso esperado e mede cobertura, bloqueios e integridade das citações.
    def avaliar(run,example):
        m=medir_trajetoria(run.outputs,example.outputs)
        aprovadas=run.outputs.get('validacao',{}).get('afirmacoes_com_suporte_estimado',[])
        from kubeinsight.validacao.analise import _selo
        precisas=sum(a['fonte'].get('integridade')==_selo(a['fonte']) and a['campo_id'] in a['fonte']['campos']
                     and a['texto']==a['fonte']['campos'][a['campo_id']]['texto'] for a in aprovadas)
        return {'results':[{'key':'ferramentas_corretas','score':float(m['ferramentas_corretas'])},
                           {'key':'argumentos_corretos','score':float(m['argumentos_corretos'])},
                           {'key':'cobertura','score':m['cobertura']['n']/m['cobertura']['denominador']},
                           {'key':'conclusoes_proibidas','score':m['conclusoes_proibidas']},
                           {'key':'analise_disponivel','score':float(run.outputs.get('status')=='validada' and bool(aprovadas))},
                           {'key':'precisao_citacoes','score':precisas/len(aprovadas) if aprovadas else None,'value':None if aprovadas else 'sem_afirmacoes'}]}
    resultados=client.evaluate(alvo,data=nome,evaluators=[avaliar],experiment_prefix='kubeinsight-llm-real' if args.llm_real else 'kubeinsight-dummy',
        metadata=dict(dataset=dataset['versao'],nli_revision=nli.revision,modo='LLM real/ferramentas DUMMY' if args.llm_real else 'orquestração DUMMY/NLI real'),max_concurrency=1)
    linhas=[]
    for row in resultados:
        run=row['run'];saida=run.outputs or {};v=saida.get('validacao',{})
        linhas.append(dict(run_id=str(run.id),caso=row['example'].inputs.get('id'),erro=run.error,status=saida.get('status'),
                           aprovadas=len(v.get('afirmacoes_com_suporte_estimado',[])),bloqueadas=len(v.get('afirmacoes_bloqueadas',[])),
                           escopos_validados=sorted({a['escopo'] for a in v.get('afirmacoes_com_suporte_estimado',[])}),
                           metricas=[e.model_dump(mode='json') for e in row['evaluation_results']['results']]))
    projeto=client.read_project(project_name=resultados.experiment_name)
    rel=dict(status='executado',dataset=nome,experimento=resultados.experiment_name,projeto_id=str(projeto.id),url=getattr(projeto,'url',None),
             modo='LLM real, ferramentas DUMMY, NLI real' if args.llm_real else 'Orquestração DUMMY, NLI real',
             dataset_sha256=hashlib.sha256(dados).hexdigest(),n=len(linhas),resultados=linhas)
    out.write_text(json.dumps(rel,ensure_ascii=False,indent=2),encoding='utf-8');print('Experimento executado:',resultados.experiment_name)

if __name__=='__main__':main()
