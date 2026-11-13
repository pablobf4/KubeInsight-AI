"""Atualização explícita da base local; só novos conteúdos chamam embeddings."""
import argparse,os,sys,json
from pathlib import Path
raiz=Path(__file__).resolve().parents[1];sys.path.insert(0,str(raiz/'src'))
from dotenv import load_dotenv
from kubeinsight.recuperacao.indice import migrar_v1,atualizar_logs,ler_geracao,rollback_indice
p=argparse.ArgumentParser();p.add_argument('--migrar-v1',action='store_true');p.add_argument('--confiar-v1',action='store_true');p.add_argument('--rollback');a=p.parse_args()
load_dotenv(raiz/'.env');destino=raiz/'data/faiss/logs_v2'
if a.migrar_v1:
    print(json.dumps(migrar_v1(raiz/'data/faiss/logs_v1',destino,confiar_indice=a.confiar_v1,caminho_logs=raiz/'data/raw/logs_erros.json')))
elif a.rollback:rollback_indice(destino,a.rollback);print('Versão ativada:',a.rollback)
else:
    from langchain_openai import OpenAIEmbeddings
    if not os.getenv('OPENAI_API_KEY'):raise SystemExit('Configure OPENAI_API_KEY localmente; atualização pode consumir embeddings de textos novos.')
    cfg,_,_=ler_geracao(destino)
    emb=OpenAIEmbeddings(model=cfg['modelo_embeddings'],max_retries=0,request_timeout=30)
    print(json.dumps(atualizar_logs(destino,raiz/'data/raw/logs_erros.json',emb)))
