"""Coordena leituras por serviço e produz um resultado geral sem síntese de LLM.

Reutiliza a ferramenta de diagnóstico, preserva as evidências locais e isola
falhas. Não altera o cluster nem transforma uma leitura vazia em atestado de saúde.
"""
import time
import uuid
from datetime import datetime,timezone

from kubeinsight.aplicacao.protecao import _sanitizar_dados
from kubeinsight.aplicacao.resumo_usuario import nome_servico,descrever_registro,horario_amigavel
from kubeinsight.dominio.consultas import Consulta
from kubeinsight.dominio.sinais_logs import sinais_do_pod
from kubeinsight.ferramentas.diagnostico import periodo_logs
from kubeinsight.infraestrutura.observabilidade import Auditoria


# [R2.3, R3.5, R4.2, R5.1] Classifica apenas dados observados e preserva a diferença entre erro, falta de registros e leitura parcial.
def resumir_servico_geral(servico,observacao):
    pods=observacao.get('pods',[])
    incompleto=bool(observacao.get('erro') or observacao.get('erros') or observacao.get('parcial') or observacao.get('pods_limitados'))
    detalhes=[]
    for pod in pods:
        amostras=sinais_do_pod(pod)
        sinais=sum(a['linhas_com_marcador'] for a in amostras)
        descricoes=list(dict.fromkeys(descrever_registro(s['texto']) for a in amostras for s in a['sinais']))
        incompleto=incompleto or bool(pod.get('containers_limitados') or pod.get('eventos_limitados') or
            any(l.get('status')=='indisponivel' or l.get('varredura') and not l['varredura']['concluida'] for l in pod.get('logs',[])))
        detalhes.append(dict(pod=pod['pod'],fase=pod.get('fase'),pronto=pod.get('pod_ready'),
            linhas_com_marcador=sinais,descricoes=descricoes,amostras=amostras))
    sinais=sum(p['linhas_com_marcador'] for p in detalhes)
    atencao=any(p.get('pod_ready') is False or p.get('em_terminacao') or
        p.get('fase') in ('Failed','Pending','Unknown') or
        any((c.get('atual') or {}).get('motivo') in ('CrashLoopBackOff','OOMKilled','ImagePullBackOff','ErrImagePull') for c in p.get('containers',[])) for p in pods)
    registros=any(l.get('status')=='ok' and (l.get('texto') or l.get('linhas_no_periodo')) for p in pods for l in p.get('logs',[]))
    situacao=('Erros nos registros' if sinais else 'Leitura incompleta' if incompleto else
        'Estado precisa de atenção' if atencao else 'Nenhum pod encontrado' if not pods else
        'Sem marcadores de erro na leitura' if registros else 'Sem registros disponíveis')
    return dict(servico=servico,nome=nome_servico(servico),consultado=True,incompleto=incompleto,
        situacao=situacao,estado_requer_atencao=atencao,pods=detalhes,linhas_com_marcador=sinais,
        observacao=observacao)


# [R2.3, R3.5, R4.2, R5.1] Consulta cada serviço confirmado, conserva falhas parciais e sinaliza os que não foram verificados.
def executar_consulta_geral(config,ferramentas,consulta,*,prazo_segundos=90,max_servicos=30):
    if any(s not in config.servicos for s in consulta.servicos):
        raise ValueError('Serviço fora do cadastro confirmado.')
    run_id=str(uuid.uuid4())
    auditoria=Auditoria(run_id,config.max_input_tokens)
    ferramenta=next((f for f in ferramentas if f.name=='investigar_pods'),None)
    janela=periodo_logs(consulta.inicio_utc,consulta.fim_utc)
    # [R3.5, R4.2] Todos os serviços recebem o mesmo início e fim, inclusive
    # quando a coleta atravessa a meia-noite durante a execução.
    inicio=janela['inicio_utc']
    fim=janela.get('fim_utc') or janela['referencia_utc']
    janela['fim_utc']=fim
    prazo=time.monotonic()+prazo_segundos
    resultados=[]
    trajetoria=[]
    for i,servico in enumerate(consulta.servicos):
        if i>=max_servicos or time.monotonic()>=prazo:
            resultados.append(dict(servico=servico,nome=nome_servico(servico),consultado=False,
                incompleto=True,situacao='Não verificado: limite da consulta geral',
                estado_requer_atencao=False,pods=[],linhas_com_marcador=0,observacao={}))
            continue
        recorte=Consulta(servico=servico,aplicacao=config.servicos[servico],ambiente='',
            intencoes=['diagnostico'],inicio_utc=inicio,fim_utc=fim)
        from kubeinsight.aplicacao.protecao import proteger_ferramentas
        argumentos=dict(servico=servico,pod='',inicio_utc=recorte.inicio_utc,fim_utc=recorte.fim_utc)
        if ferramenta is None:
            observacao=dict(erro='A ferramenta de investigação está indisponível.')
        else:
            try:observacao=proteger_ferramentas([ferramenta],recorte)[0].invoke(argumentos,config={'callbacks':[auditoria]})
            except Exception as erro:
                observacao=dict(erro='Não foi possível concluir a leitura deste serviço.',tipo_erro=type(erro).__name__)
        if not isinstance(observacao,dict):observacao=dict(erro='A fonte retornou um resultado não reconhecido.')
        item=resumir_servico_geral(servico,_sanitizar_dados(observacao))
        resultados.append(item)
        trajetoria.append(dict(ferramenta='investigar_pods',argumentos=argumentos,
            status='erro' if observacao.get('erro') else 'parcial' if item['incompleto'] else 'ok'))
    # Prioriza os serviços com evidências de erro e mantém todos os demais na lista.
    resultados.sort(key=lambda r:(not bool(r['linhas_com_marcador']),not r['incompleto'],not r['estado_requer_atencao'],r['nome']))
    parcial=any(r['incompleto'] for r in resultados)
    retorno=dict(tipo_consulta='geral',status='parcial' if parcial else 'concluida',
        run_id=run_id,modo=config.modo,escopo=dict(tipo='geral',servicos=consulta.servicos,
            inicio_utc=janela['inicio_utc'],fim_utc=janela.get('fim_utc','')),
        consultado_em_utc=datetime.now(timezone.utc).isoformat(),janela_logs=janela,
        resultados_gerais=resultados,trajetoria=trajetoria,
        totais=dict(servicos=len(resultados),verificados=sum(r['consultado'] for r in resultados),
            com_sinais_de_erro=sum(bool(r['linhas_com_marcador']) for r in resultados),
            incompletos=sum(r['incompleto'] for r in resultados),pods=sum(len(r['pods']) for r in resultados)))
    retorno['resposta']=texto_consulta_geral(retorno)
    retorno['auditoria']=auditoria.salvar(config.raiz/'data/auditoria/runs.jsonl',
        status=retorno['status'],modo=config.modo,tipo_consulta='geral',trajetoria=trajetoria,totais=retorno['totais'])
    return retorno


# [R3.5, R5.1, R5.5] Exporta o mesmo panorama para CLI e download, sem anunciar ausência global de erros.
def texto_consulta_geral(resultado):
    totais=resultado['totais']
    linhas=['Verificação geral dos serviços cadastrados',
        'Dados fictícios de demonstração.' if resultado['modo']=='demo' else 'Consulta real, somente leitura.',
        'Registros de '+horario_amigavel(resultado['janela_logs']['inicio_utc'])+' até '+horario_amigavel(resultado['janela_logs']['fim_utc'])+' (Brasília).',
        f"{totais['verificados']} de {totais['servicos']} serviços consultados; {totais['pods']} pods retornados.",
        f"Serviços com sinais de erro: {totais['com_sinais_de_erro']}. Leituras incompletas ou não realizadas: {totais['incompletos']}."]
    for item in resultado['resultados_gerais']:
        linhas.append(item['nome']+': '+item['situacao']+(' · leitura incompleta' if item['incompleto'] else ''))
        for pod in item['pods']:
            if pod['linhas_com_marcador'] or pod['pronto'] is False:
                linhas.append('  Pod '+pod['pod']+f" · {pod['linhas_com_marcador']} linha(s) com marcadores de erro ou exceção.")
                linhas.extend('  '+d for d in pod['descricoes'][:3])
    linhas.append('A consulta cobre somente os serviços cadastrados na conexão atual. Pod em execução e ausência de marcadores não comprovam funcionamento sem falhas. Logs retidos, formatos reconhecidos e limites de leitura restringem a cobertura.')
    return '\n'.join(linhas)
