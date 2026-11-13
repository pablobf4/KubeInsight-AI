"""Integrações locais reais; --kubernetes faz somente leituras do contexto explícito.

Sem OpenAI não faz consulta semântica FAISS: carregar/reconstruir vetores não
comprova recuperação semântica. Só registra contagens e hashes, sem logs reais.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
from datetime import datetime,timezone
raiz=Path(__file__).resolve().parents[1];sys.path.insert(0,str(raiz/'src'))
from dotenv import load_dotenv
load_dotenv(raiz/'.env')
from kubeinsight.validacao.analise import VerificadorNLI
from kubeinsight.academia.avaliacao import avaliar_nli
from kubeinsight.recuperacao.indice import migrar_v1,ler_geracao
from kubeinsight.recuperacao.proveniencia import carregar_catalogo,enriquecer_referencias
from kubeinsight.ferramentas.investigacoes import criar_ferramenta_investigacoes

# [R2.6, R4.4, R5.1] Verifica dependências, limites do NLI e índice existente, registrando falhas sem inventar evidências.
def main():
    import torch
    torch.set_num_threads(min(4,os.cpu_count() or 1))
    p=argparse.ArgumentParser();p.add_argument('--kubernetes',action='store_true');p.add_argument('--contexto',default='');p.add_argument('--namespace',default='default');args=p.parse_args()
    rel=dict(executado_em_utc=datetime.now(timezone.utc).isoformat(),python=sys.executable,versoes={n:importlib.metadata.version(n) for n in ('transformers','torch','langchain-classic','langchain-core','faiss-cpu','kubernetes')})
    out=raiz/'artifacts';out.mkdir(exist_ok=True)
    try:
        nli=VerificadorNLI();dados=json.loads((raiz/'evaluation/nli_v1.json').read_text(encoding='utf-8'))
        rel['nli']=avaliar_nli(nli,dados)
        limites=[]
        for alvo in (511,512,513):
            par=None
            for k in range(480,520):
                premissa='test '*k;hipotese='b'
                if nli.contar_par(premissa,hipotese)==alvo:par=(premissa,hipotese);break
            if par:
                r=nli.avaliar(*par);limites.append(dict(tokens=alvo,estado=r.get('erro','inferido'),escores=r if 'erro' not in r else None))
            else:limites.append(dict(tokens=alvo,estado='par_nao_construido'))
        rel['nli']['limites_reais']=limites
    except Exception as e:rel['nli']=dict(status='erro',tipo=type(e).__name__)
    try:
        # O teste não pode restaurar v1 sobre uma base operacional atualizada.
        destino=raiz/'artifacts/migracao-v1-integracao'
        rel['indice']=migrar_v1(raiz/'data/faiss/logs_v1',destino,confiar_indice=True)
        rel['indice_repeticao']=migrar_v1(raiz/'data/faiss/logs_v1',destino,confiar_indice=True)
        m,docs,idx=ler_geracao(destino);cat=carregar_catalogo(raiz/'data/raw/logs_erros.json')
        ref_total=ref_match=0
        for d in docs:
            r=dict(evidencias=[dict(aplicacao=d['metadata']['aplicacao'],referencias=d['metadata']['referencias'])])
            enriquecer_referencias(r,cat);ref_total+=len(d['metadata']['referencias']);ref_match+=r['referencias_com_catalogo_origem']
        rel['catalogo']=dict(ocorrencias=len(cat),referencias=ref_total,vinculadas=ref_match)
    except Exception as e:rel['indice']=dict(status='erro',tipo=type(e).__name__)
    try:
        r=criar_ferramenta_investigacoes(raiz/'data/kubeinsight.db').invoke({'servico':'auth'})
        rel['sqlite']={k:v for k,v in r.items() if k!='investigacoes'}
    except Exception as e:rel['sqlite']=dict(status='erro',tipo=type(e).__name__)
    if args.kubernetes:
        try:
            from kubeinsight.ferramentas.kubernetes import criar_ferramentas_kubernetes
            rel['kubernetes']=[]
            for f in criar_ferramentas_kubernetes(args.contexto,args.namespace,timeout=10):
                r=f.invoke({'servico':'auth'})
                rel['kubernetes'].append(dict(ferramenta=f.name,**{k:v for k,v in r.items() if k!='pods'}))
        except Exception as e:rel['kubernetes']=dict(status='erro',tipo=type(e).__name__)
    servicos=json.loads((out/'servicos-reais.json').read_text(encoding='utf-8')) if (out/'servicos-reais.json').exists() else {}
    rel['openai']=dict(**servicos.get('openai',dict(status='nao_executado' if os.getenv('OPENAI_API_KEY') else 'bloqueado')),evidencia='artifacts/servicos-reais.json')
    langsmith=json.loads((out/'langsmith-status.json').read_text(encoding='utf-8')) if (out/'langsmith-status.json').exists() else {}
    rel['langsmith']={k:langsmith.get(k) for k in ('status','experimento','url','n')}
    (out/'integracoes.json').write_text(json.dumps(rel,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:({j:v for j,v in obj.items() if j not in ('calibracao','teste')} if k=='nli' else obj) for k,obj in rel.items()},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
