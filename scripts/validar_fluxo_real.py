"""Integração real multi-turno com relatório local; respeita a configuração de tracing.

Faz apenas GET/SELECT/embedding de consulta e síntese. Respostas completas ficam
no arquivo local de evidências e, se habilitado, no LangSmith; nunca na saída
de terminal deste script.
"""
import json
import logging
import os
import sys
import uuid
from datetime import datetime,timezone
from pathlib import Path
raiz=Path(__file__).resolve().parents[1];sys.path.insert(0,str(raiz/'src'))
from kubeinsight.infraestrutura.configuracao import Configuracao
from kubeinsight.aplicacao.fabrica import criar_conversa

# [R2.4, R3.6, R5.2] Exercita dois turnos com dependências reais e registra fontes, continuidade e estado da validação.
def main():
    logging.getLogger('langsmith').setLevel(logging.CRITICAL)
    import torch
    torch.set_num_threads(min(4,os.cpu_count() or 1))
    c=Configuracao.do_ambiente(raiz);c.modo='real';c.validar()
    bot=criar_conversa(c);sessao='integracao-real-'+uuid.uuid4().hex[:12]
    perguntas=[
        'Verifique os pods do auth em Homolog, procure erros históricos de login na aplicação LicitaSoft.Auth e consulte as investigações registradas para auth. Separe estado atual de histórico.',
        'e as métricas dele?',
    ]
    linhas=[]
    for p in perguntas:
        r=bot.invoke(p,sessao=sessao)
        v=r.get('validacao',{})
        resumo=dict(pergunta=p,run_id=r.get('run_id'),status=r['status'],escopo=r.get('escopo'),trajetoria=r.get('trajetoria'),
                    consultas_faltantes=r.get('consultas_faltantes'),erro_analise=v.get('erro'),etapa=v.get('etapa'),tipo_erro=v.get('tipo_erro'),
                    aprovadas=len(v.get('afirmacoes_com_suporte_estimado',[])),bloqueadas=len(v.get('afirmacoes_bloqueadas',[])),
                    motivos_bloqueio=[a['motivo'] for a in v.get('afirmacoes_bloqueadas',[])],verificacao=v.get('verificacao'),auditoria=r.get('auditoria'))
        resumo['escopos_validados']=sorted({a['escopo'] for a in v.get('afirmacoes_com_suporte_estimado',[])})
        resumo['cobertura']=v.get('cobertura')
        if 'historico' in r.get('escopo',{}).get('intencoes',[]):resumo['cobertura_fontes_ok']=set(resumo['escopos_validados'])=={'atual','historico','investigacao'}
        else:resumo['cobertura_fontes_ok']=True
        linhas.append(resumo);print(json.dumps(resumo,ensure_ascii=False),flush=True)
        # Arquivo local ignorado pelo Git para revisão pelo aluno; não é upload.
        (raiz/'artifacts'/f'resposta-{r.get("run_id","esclarecimento")}.txt').write_text(r['resposta'],encoding='utf-8')
    nova=bot.invoke('e as métricas dele?',sessao='sem-contexto-'+uuid.uuid4().hex[:8])
    rel=dict(executado_em_utc=datetime.now(timezone.utc).isoformat(),modo='LLM/API/FAISS/SQLite/NLI reais',sessao=sessao,
             revisao_nli=getattr(bot.verificador,'revision',None),turnos=linhas,sessao_isolada=nova['status']=='esclarecimento',
             sucesso=all(r['status']=='validada' and not r.get('consultas_faltantes') and r['cobertura_fontes_ok'] for r in linhas) and nova['status']=='esclarecimento')
    (raiz/'artifacts/fluxo-real.json').write_text(json.dumps(rel,ensure_ascii=False,indent=2),encoding='utf-8')
    print('FLUXO_REAL_SUCESSO',rel['sucesso'])

if __name__=='__main__':main()
