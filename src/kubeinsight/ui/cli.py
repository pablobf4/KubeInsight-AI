"""CLI: python -m kubeinsight; a mesma fachada atende a interface Streamlit."""
import argparse
import json
from kubeinsight.infraestrutura.configuracao import Configuracao
from kubeinsight.aplicacao.fabrica import criar_conversa

# [apoio R5.2, R5.4] Interpreta as opções de terminal e envia cada pergunta à mesma fachada usada pelo Streamlit.
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--modo',choices=['demo','real']);parser.add_argument('--sem-nli',action='store_true')
    parser.add_argument('--sessao',default='principal');parser.add_argument('--pergunta');parser.add_argument('--json',action='store_true')
    args=parser.parse_args();c=Configuracao.do_ambiente()
    if args.modo:c.modo=args.modo
    conversa=criar_conversa(c,usar_nli=not args.sem_nli)
    while True:
        p=args.pergunta or input('KubeInsight (sair encerra)> ')
        if p.strip().lower()=='sair':break
        r=conversa.invoke(p,sessao=args.sessao)
        print(json.dumps({k:v for k,v in r.items() if k!='history_output'},ensure_ascii=False,indent=2) if args.json else r['resposta'])
        if args.pergunta:break

if __name__=='__main__':main()
