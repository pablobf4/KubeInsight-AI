"""Investigação por leituras limitadas de pods, eventos e stdout/stderr.

Não usa exec, não cria containers e não altera recursos. O integrador entrega
apenas contagens ao modelo de orquestração e ao NLI. O tracing opcional pode
registrar as saídas das ferramentas no LangSmith.
"""
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
import re
import time
import math
from kubernetes.client.exceptions import ApiException
from urllib3.exceptions import HTTPError
from langchain_core.tools import tool
from kubeinsight.recuperacao.proveniencia import sanitizar
from kubeinsight.ferramentas.leitura_logs import ler_logs,BYTES_VARREDURA_LOG,BYTES_VARREDURA_TOTAL

MAX_PODS=5
MAX_CONTAINERS=5
MAX_EVENTOS=20
LINHAS_LOG=100
BYTES_LOG=8192
LINHAS_LOG_PERIODO=1000
BYTES_LOG_PERIODO=65536

# [R2.4, R4.2] Fornece o relógio UTC que pode ser substituído nos testes de recorte temporal.
def _agora_utc():return datetime.now(timezone.utc)

# [R2.4, R4.2] Início do dia de Brasília, sem confundir meia-noite local com UTC.
def periodo_logs_hoje(agora=None):
    """Início do dia de Brasília, sem confundir meia-noite local com UTC."""
    agora=agora or _agora_utc()
    inicio=agora.astimezone(ZoneInfo('America/Sao_Paulo')).replace(hour=0,minute=0,second=0,microsecond=0)
    return dict(tipo='hoje',fuso='America/Sao_Paulo',inicio_local=inicio.isoformat(),
        inicio_utc=inicio.astimezone(timezone.utc).isoformat(),referencia_utc=agora.astimezone(timezone.utc).isoformat())


# [R3.5, R4.2] Valida o intervalo pedido e limita o fim efetivo ao instante da coleta, sem inventar logs futuros.
def periodo_logs(inicio_utc='',fim_utc='',agora=None):
    agora=agora or _agora_utc()
    if not inicio_utc and not fim_utc:
        return periodo_logs_hoje(agora)
    if not inicio_utc or not fim_utc:
        raise ValueError('Informe início e fim do período dos logs.')
    inicio=datetime.fromisoformat(inicio_utc.replace('Z','+00:00'))
    fim=datetime.fromisoformat(fim_utc.replace('Z','+00:00'))
    if inicio.tzinfo is None or fim.tzinfo is None or inicio>fim or inicio>agora:
        raise ValueError('Período inválido ou totalmente futuro.')
    efetivo=min(fim,agora)
    fuso=ZoneInfo('America/Sao_Paulo')
    return dict(tipo='intervalo',fuso='America/Sao_Paulo',
        inicio_utc=inicio.astimezone(timezone.utc).isoformat(),
        fim_utc=efetivo.astimezone(timezone.utc).isoformat(),
        inicio_local=inicio.astimezone(fuso).isoformat(),fim_local=efetivo.astimezone(fuso).isoformat(),
        fim_solicitado_utc=fim.astimezone(timezone.utc).isoformat(),
        fim_solicitado_local=fim.astimezone(fuso).isoformat(),fim_limitado_a_coleta=fim>agora,
        referencia_utc=agora.astimezone(timezone.utc).isoformat())


# [R4.2, R5.1] Filtra timestamps das linhas para cumprir o limite final, ausente no contrato do cliente de logs.
def filtrar_logs_periodo(texto,periodo):
    inicio=datetime.fromisoformat(periodo['inicio_utc'])
    fim=datetime.fromisoformat(periodo['fim_utc'])
    aceitas=[];sem_timestamp=0;fora=0
    linhas=texto.splitlines()
    for linha in linhas:
        m=re.match(r'^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d))\s',linha)
        try:
            data=datetime.fromisoformat(m[1].replace('Z','+00:00')) if m else None
        except ValueError:data=None
        if data is None:
            sem_timestamp+=1
        elif inicio<=data<=fim:
            aceitas.append(linha)
        else:fora+=1
    texto='\n'.join(aceitas[:LINHAS_LOG_PERIODO])
    texto=texto.encode('utf-8')[:BYTES_LOG_PERIODO].decode('utf-8',errors='ignore')
    return dict(texto=texto,linhas_recebidas=len(linhas),linhas_amostra=len(texto.splitlines()),
        linhas_fora_periodo=fora,linhas_sem_timestamp=sem_timestamp,
        linhas_limitadas=len(aceitas)>LINHAS_LOG_PERIODO)

# [R2.4, R4.2] Converte datas do cliente Kubernetes para representação serializável.
def _data(valor):
    return valor.isoformat() if isinstance(valor,datetime) else str(valor) if valor else None

# [R2.4, R4.2] Converte e sanitiza textos da API antes de guardar eventos ou mensagens.
def _texto(valor,limite=2048):
    return sanitizar(str(valor or ''))[:limite]

# [R2.4, R4.2] Projeta o estado de container sem transformar motivos reportados em causa confirmada.
def _estado(estado):
    if estado is None:return None
    for nome in ('waiting','terminated','running'):
        item=getattr(estado,nome,None)
        if item is not None:
            return dict(estado=nome,motivo=_texto(getattr(item,'reason',None)) or None,
                mensagem=_texto(getattr(item,'message',None)) or None,
                codigo_saida=getattr(item,'exit_code',None),sinal=getattr(item,'signal',None),
                iniciado_em_utc=_data(getattr(item,'started_at',None)),
                encerrado_em_utc=_data(getattr(item,'finished_at',None)))
    return None

# [R2.4, R4.2] Usa o cliente CoreV1 configurado; injetável nos testes sem rede.
def criar_ferramenta_diagnostico(api,contexto,namespace,timeout=10):
    """Usa o cliente CoreV1 configurado; injetável nos testes sem rede."""
    # [R2.4, R4.2] Consulta estado/eventos atuais e amostras de logs retidos no período confirmado.
    @tool
    def investigar_pods(servico: str,pod: str='',inicio_utc: str='',fim_utc: str='')->dict:
        """Consulta estado/eventos atuais e logs retidos no período informado.

        Inclui logs anteriores quando há reinicialização ou estado anterior.
        Informe a label app cadastrada e, opcionalmente, o nome exato do pod.
        Preserve inicio_utc/fim_utc do recorte JSON; vazios consultam desde hoje em Brasília.
        As datas filtram logs, não reconstroem estados passados ou pods removidos.
        Não exige aplicação histórica mapeada. Somente leitura, sem executar comandos.
        """
        from kubeinsight.ferramentas.kubernetes import normalizar_servico
        try:periodo=periodo_logs(inicio_utc,fim_utc)
        except ValueError:return dict(erro='Período inválido: informe início/fim ISO8601 com fuso e início não futuro.',codigo='recorte_invalido')
        inicio_logs=datetime.fromisoformat(periodo['inicio_utc'])
        intervalo=periodo['tipo']=='intervalo'
        limite_linhas=LINHAS_LOG_PERIODO if intervalo else LINHAS_LOG
        limite_bytes=BYTES_LOG_PERIODO if intervalo else BYTES_LOG
        bytes_restantes=BYTES_VARREDURA_TOTAL
        prazo=time.monotonic()+45
        # [R2.4, R4.2] Executa uma leitura da API respeitando o orçamento de tempo da investigação.
        def ler(metodo,**args):
            restante=prazo-time.monotonic()
            if restante<=0:raise TimeoutError('Limite total da coleta.')
            args['_request_timeout']=min(timeout,restante)
            return metodo(**args)
        try:
            servico=normalizar_servico(servico)
            if not servico or (pod and not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?',pod)):
                return dict(erro='Informe serviço e nome de pod válidos.',codigo='recorte_invalido')
        except ValueError:return dict(erro='Serviço inválido.',codigo='recorte_invalido')
        retorno=dict(servico=servico,pod_solicitado=pod or None,contexto=contexto,namespace=namespace,
            consultado_em_utc=_agora_utc().isoformat(),janela_logs=periodo,
            limites=dict(pods=MAX_PODS,containers_por_pod=MAX_CONTAINERS,eventos_por_pod=MAX_EVENTOS,
                linhas_por_log=limite_linhas,bytes_por_log=limite_bytes,
                bytes_varredura_por_log=BYTES_VARREDURA_LOG,bytes_varredura_total=BYTES_VARREDURA_TOTAL),pods=[],erros=[],limitacoes=[
                'A varredura analisa stdout/stderr retidos no recorte, com limites de tempo e bytes. A exibição guarda contexto de erros ou uma amostra recente; não cobre arquivos internos nem logs já removidos.',
                'Eventos podem expirar. Ausência de eventos ou logs não comprova ausência de falhas.',
                'Estado, reinicializações e eventos são observados na coleta atual; o intervalo explícito é aplicado às amostras de logs.',
                'Somente pods ainda existentes e logs retidos pelo Kubernetes podem ser lidos. Pods removidos e arquivos rotacionados exigem uma fonte histórica centralizada.',
                'Logs anteriores, quando disponíveis, correspondem à instância anterior do container neste mesmo pod.',
                'São observações em momentos próximos; não constituem um snapshot transacional nem uma causa confirmada.'])
        # [R2.4, R4.2] Registra a fonte e o tipo de falha mantendo as observações obtidas em outras leituras.
        def falha(fonte,erro,nome=None,container=None):
            retorno['erros'].append(dict(fonte=fonte,pod=nome,container=container,
                status_http=getattr(erro,'status',None),tipo_erro=type(erro).__name__,
                mensagem='Acesso negado à leitura.' if getattr(erro,'status',None)==403 else 'Leitura não disponível.'))
        try:
            resposta=ler(api.list_namespaced_pod,namespace=namespace,label_selector='app='+servico,
                field_selector='metadata.name='+pod if pod else '',limit=MAX_PODS+1,_request_timeout=timeout)
        except (ApiException,HTTPError,OSError,TimeoutError) as erro:
            falha('pods',erro)
            return dict(**retorno,erro='Não foi possível consultar os pods para investigação.',codigo='pods_indisponiveis')
        candidatos=[p for p in resposta.items if p.metadata and (p.metadata.labels or {}).get('app')==servico
            and (not pod or p.metadata.name==pod)]
        retorno['pods_limitados']=len(candidatos)>MAX_PODS or bool(getattr(resposta.metadata,'var_continue',None) or getattr(resposta.metadata,'_continue',None))
        for item in sorted(candidatos,key=lambda p:p.metadata.name)[:MAX_PODS]:
            nome=item.metadata.name;uid=item.metadata.uid;s=item.status
            if not uid:
                falha('identidade do pod',ValueError(),nome);continue
            prontos=(s.container_statuses or []) if s else []
            todos=[('aplicacao',c) for c in prontos]+[('init',c) for c in ((s.init_container_statuses or []) if s else [])]
            estados={(tipo,c.name):c for tipo,c in todos}
            # Inclui containers declarados ainda sem status, preservando ausências.
            declarados=[('aplicacao',c) for c in (item.spec.containers or [])] if item.spec else []
            declarados += [('init',c) for c in ((item.spec.init_containers or []) if item.spec else [])]
            nomes=list(dict.fromkeys([(t,c.name) for t,c in declarados]+list(estados)))
            p=dict(pod=nome,uid=uid,fase=s.phase if s else None,
                criado_em_utc=_data(item.metadata.creation_timestamp),
                pod_ready=next((c.status=='True' for c in (s.conditions or []) if c.type=='Ready'),None) if s else None,
                em_terminacao=item.metadata.deletion_timestamp is not None,
                containers_prontos=sum(c.ready is True for c in prontos) if s and s.container_statuses is not None else None,
                total_containers=len(item.spec.containers or []) if item.spec else None,
                reinicializacoes=sum(c.restart_count for c in prontos) if prontos and all(c.restart_count is not None for c in prontos) else None,
                condicoes=[dict(tipo=c.type,status=c.status,motivo=_texto(c.reason),mensagem=_texto(c.message),
                    transicao_em_utc=_data(c.last_transition_time)) for c in (s.conditions or [])] if s else [],
                containers=[],containers_limitados=len(nomes)>MAX_CONTAINERS,eventos=[],eventos_status='ok',logs=[])
            for tipo,container in nomes[:MAX_CONTAINERS]:
                c=estados.get((tipo,container));anterior=_estado(c.last_state) if c else None
                reinicios=c.restart_count if c else None
                p['containers'].append(dict(nome=container,tipo=tipo,pronto=c.ready if c else None,
                    reinicializacoes=reinicios,atual=_estado(c.state) if c else None,anterior=anterior))
                for prev in (False,True):
                    log=dict(container=container,tipo_container=tipo,anterior=prev,texto='',amostra_limitada=True)
                    if prev and not ((reinicios is not None and reinicios>0) or anterior):
                        log['status']='nao_aplicavel' if reinicios==0 else 'nao_verificado'
                        p['logs'].append(log);continue
                    try:
                        orcamento=min(bytes_restantes,BYTES_VARREDURA_LOG)
                        if orcamento<=0:raise TimeoutError('Limite total de bytes da varredura.')
                        argumentos=dict(name=nome,namespace=namespace,container=container,
                            previous=prev,since_seconds=max(1,math.ceil((_agora_utc()-inicio_logs).total_seconds())),
                            limit_bytes=orcamento+1,timestamps=True,follow=False,
                            _preload_content=False,_request_timeout=timeout)
                        # [R4.2, R5.1] Analisa antes de resumir: uma falha antiga não desaparece
                        # porque centenas de mensagens informativas foram escritas depois.
                        resposta_logs=ler(api.read_namespaced_pod_log,**argumentos)
                        log.update(ler_logs(resposta_logs,periodo,limite_bytes=orcamento,prazo=prazo,
                            linhas_amostra=limite_linhas,bytes_amostra=limite_bytes))
                        bytes_restantes-=log['varredura']['bytes_lidos']
                        log.update(status='ok' if log['linhas_no_periodo'] else
                            'sem_linhas_no_periodo' if intervalo and log['linhas_recebidas'] else 'vazio',
                            consultado_em_utc=_agora_utc().isoformat())
                        if not log['varredura']['concluida']:
                            retorno['erros'].append(dict(fonte='varredura dos logs',pod=nome,container=container,
                                tipo_erro='varredura_incompleta',status_http=None,
                                mensagem='A leitura dos logs ficou incompleta; motivo: '+log['varredura']['motivo_limite']+'. Restrinja o período e consulte novamente.'))
                            if not log['linhas_no_periodo']:log['status']='indisponivel'
                    except (ApiException,HTTPError,OSError,TimeoutError) as erro:
                        log.update(status='indisponivel',status_http=getattr(erro,'status',None))
                        falha('logs anteriores' if prev else 'logs atuais',erro,nome,container)
                    p['logs'].append(log)
            try:
                eventos=ler(api.list_namespaced_event,namespace=namespace,field_selector='involvedObject.uid='+uid,
                    limit=MAX_EVENTOS+1,_request_timeout=timeout)
                validos=[e for e in eventos.items if e.involved_object and e.involved_object.uid==uid
                    and e.involved_object.name==nome and e.involved_object.namespace==namespace]
                p['eventos_limitados']=len(validos)>MAX_EVENTOS or bool(getattr(eventos.metadata,'var_continue',None) or getattr(eventos.metadata,'_continue',None))
                validos.sort(key=lambda e:_data(e.last_timestamp or e.event_time or e.first_timestamp) or '',reverse=True)
                p['eventos']=[dict(uid=e.metadata.uid if e.metadata else None,tipo=e.type,motivo=_texto(e.reason),
                    mensagem=_texto(e.message),contagem=e.count,
                    primeiro_em_utc=_data(e.first_timestamp),ultimo_em_utc=_data(e.last_timestamp or e.event_time)) for e in validos[:MAX_EVENTOS]]
            except (ApiException,HTTPError,OSError,TimeoutError) as erro:
                p['eventos_status']='indisponivel';falha('eventos',erro,nome)
            # Evita atribuir leituras de um pod recriado ao UID observado inicialmente.
            try:
                atual=ler(api.read_namespaced_pod,name=nome,namespace=namespace,_request_timeout=timeout)
                if atual.metadata.uid!=uid or (atual.metadata.labels or {}).get('app')!=servico:
                    falha('pod alterado durante a coleta',ValueError(),nome)
                    p.update(logs=[],eventos=[],eventos_status='identidade_alterada',coleta_descartada=True)
            except (ApiException,HTTPError,OSError,TimeoutError) as erro:
                falha('revalidação do pod',erro,nome)
                p.update(logs=[],eventos=[],eventos_status='identidade_nao_revalidada',coleta_descartada=True)
            retorno['pods'].append(p)
        retorno.update(quantidade=len(retorno['pods']),parcial=bool(retorno['erros']))
        return retorno
    return investigar_pods
