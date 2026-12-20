"""CLI: python -m kubeinsight; a mesma fachada atende a interface Streamlit."""
import argparse
import json
import sys
from kubeinsight.infraestrutura.configuracao import Configuracao
from kubeinsight.aplicacao.fabrica import criar_conversa

# [apoio R5.2, R5.4] Interpreta as opções de terminal e envia cada pergunta à mesma fachada usada pelo Streamlit.
def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='backslashreplace')
    parser=argparse.ArgumentParser()
    parser.add_argument('--decisao', choices=['aprovar', 'rejeitar', 'somente_pods'])
    parser.add_argument('--checkpoint')
    parser.add_argument('--modo',choices=['demo','real']);parser.add_argument('--sem-nli',action='store_true')
    parser.add_argument('--sessao',default='principal');parser.add_argument('--pergunta');parser.add_argument('--json',action='store_true')
    args=parser.parse_args();c=Configuracao.do_ambiente()
    if bool(args.decisao) != bool(args.checkpoint) or (args.decisao and args.pergunta):
        parser.error('Use --checkpoint e --decisao juntos, sem --pergunta.')
    if args.modo:c.modo=args.modo
    conversa=criar_conversa(c,usar_nli=not args.sem_nli)
    while True:
        p='' if args.decisao else args.pergunta or input('KubeInsight (sair encerra)> ')
        if p.strip().lower()=='sair':break
        def progresso(evento):
            print(json.dumps(evento, ensure_ascii=False), file=sys.stderr, flush=True)
        decisao = dict(id=args.checkpoint, acao=args.decisao) if args.decisao else None
        r=conversa.invoke(p,sessao=args.sessao,decisao=decisao,ao_evento=progresso)
        if r['status'] == 'aguardando_aprovacao' and not args.json:
            print(r['resposta'], json.dumps(r['autorizacao'],ensure_ascii=False), r['id'], sep='\n')
            if args.pergunta:
                print('Retome na mesma sessão com --checkpoint ID --decisao ACAO')
                break
            acao = input('Decisão (' + ', '.join(r['autorizacao']['acoes']) + ')> ').strip()
            r = conversa.invoke('', sessao=args.sessao, decisao=dict(id=r['id'],acao=acao), ao_evento=progresso)
        print(json.dumps({k:v for k,v in r.items() if k!='history_output'},ensure_ascii=True,indent=2) if args.json else r['resposta'])
        if args.pergunta or args.decisao:break

if __name__=='__main__':main()
