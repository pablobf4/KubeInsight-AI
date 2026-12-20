"""Fixtures DUMMY e modelo de orquestração determinístico, sem serviços externos.

Executa o mesmo AgentExecutor e verificação do modo real. Não representa
function calling de um LLM remoto, nem certifica qualidade do NLI.
"""
import json
from datetime import datetime,timezone
from langchain_core.tools import tool
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage,HumanMessage,ToolMessage
from langchain_core.outputs import ChatResult,ChatGeneration

# [apoio R2.2, R2.4, R5.2 (DUMMY)] Modelo determinístico para testar contratos de chamadas de ferramentas sem conta ou API externa.
class ModeloDemo(BaseChatModel):
    # [apoio R2.2, R2.4, R5.2 (DUMMY)] Identifica o modelo como DUMMY na infraestrutura de execução LangChain.
    @property
    def _llm_type(self): return 'dummy-local-explicito'
    # [apoio R2.2, R2.4, R5.2 (DUMMY)] Aceita o contrato de ferramentas para manter a mesma interface do modelo remoto.
    def bind_tools(self,tools,**kwargs): return self
    # [apoio R2.2, R2.4, R5.2 (DUMMY)] Transforma as intenções do plano em chamadas DUMMY e encerra após receber as observações.
    def _generate(self,messages,stop=None,run_manager=None,**kwargs):
        ultimo=max(i for i,m in enumerate(messages) if isinstance(m,HumanMessage))
        if any(isinstance(m,ToolMessage) for m in messages[ultimo:]):
            resposta=AIMessage(content='Consultas dummy encerradas; rascunho não publicável.')
        else:
            req=json.loads(messages[ultimo].content);s=req['consulta'];calls=[]
            for intent,nome in [('pods','consultar_pods'),('metricas','consultar_metricas'),('historico','buscar_erros_historicos'),('investigacoes','consultar_investigacoes'),('diagnostico','investigar_pods')]:
                if intent not in s['intencoes']: continue
                args={'servico':s['servico']}
                if intent=='historico': args=dict(pergunta=req['pergunta'],aplicacao=s['aplicacao'],ambiente=s['ambiente'],inicio_utc=s['inicio_utc'],fim_utc=s['fim_utc'])
                if intent=='investigacoes':args.update(inicio_utc=s['inicio_utc'],fim_utc=s['fim_utc'])
                if intent=='diagnostico':
                    args['pod']=s.get('pod','')
                    if s['inicio_utc'] or s['fim_utc']:args.update(inicio_utc=s['inicio_utc'],fim_utc=s['fim_utc'])
                calls.append(dict(name=nome,args=args,id=f'dummy-{len(calls)}',type='tool_call'))
            resposta=AIMessage(content='',tool_calls=calls)
        return ChatResult(generations=[ChatGeneration(message=resposta)])

# [apoio R2.2, R2.4, R5.2 (DUMMY)] Retorna contratos iguais aos reais, marcados como demonstração na fonte.
def criar_ferramentas_demo():
    """Retorna contratos iguais aos reais, marcados como demonstração na fonte."""
    # [apoio R2.2, R2.4, R5.2 (DUMMY)] Acrescenta modo, origem e instante de consulta para que dados fictícios permaneçam identificados.
    def base():return dict(modo='demo',origem='DUMMY',contexto='cluster-DUMMY',namespace='demo',consultado_em_utc=datetime.now(timezone.utc).isoformat())
    # [apoio R2.2, R2.4, R5.2 (DUMMY)] Consulta pods DUMMY por serviço; não acessa cluster.
    @tool
    def consultar_pods(servico: str='')->dict:
        """Consulta pods DUMMY por serviço; não acessa cluster."""
        return dict(**base(),filtro_servico=servico,quantidade=1,pods=[dict(pod=servico+'-dummy',servico=servico,fase='Running',pod_ready=True,em_terminacao=False,reinicializacoes=0)])
    # [apoio R2.2, R2.4, R5.2 (DUMMY)] Consulta amostra DUMMY de CPU e memória.
    @tool
    def consultar_metricas(servico: str='')->dict:
        """Consulta amostra DUMMY de CPU e memória."""
        return dict(**base(),filtro_servico=servico,quantidade=1,pods=[dict(pod=servico+'-dummy',coletado_em='2026-01-01T00:00:00Z',janela='30s',containers=[dict(nome='app',cpu_original='250m',cpu_milicores=250.,memoria_original='64Mi',memoria_mib=64.)])])
    # [apoio R2.2, R2.4, R5.2 (DUMMY)] Busca duas ocorrências DUMMY separadas, sem API de embeddings.
    @tool
    def buscar_erros_historicos(pergunta: str,aplicacao: str='',ambiente: str='',inicio_utc: str='',fim_utc: str='')->dict:
        """Busca duas ocorrências DUMMY separadas, sem API de embeddings."""
        evidencias=[]
        for rid,msg,status,nivel,tipo in [('D-1','Senha inválida.',422,'Warning','ValidacaoException'),('D-2','E-mail não cadastrado.',500,'Error','System.ArgumentException')]:
            evidencias.append(dict(conteudo_id='conteudo-'+rid,aplicacao=aplicacao,tipo_excecao=tipo,mensagem_erro=msg,texto='Mensagem: '+msg,referencias=[dict(registro_id=rid,chunk_id='chunk-'+rid,ambiente=ambiente,timestamp_utc='2026-01-01T00:00:00Z',origem='DUMMY',campos_origem=dict(mensagem=msg,status_http=status,nivel=nivel,tipo_excecao=tipo))]))
        if inicio_utc or fim_utc:
            from datetime import datetime
            t=datetime.fromisoformat('2026-01-01T00:00:00+00:00')
            if (inicio_utc and t<datetime.fromisoformat(inicio_utc.replace('Z','+00:00'))) or (fim_utc and t>datetime.fromisoformat(fim_utc.replace('Z','+00:00'))): evidencias=[]
        return dict(**base(),pergunta=pergunta,aplicacao_filtrada=aplicacao,ambiente_filtrado=ambiente,quantidade_trechos=len(evidencias),contexto_limitado=False,referencias_limitadas=False,evidencias=evidencias)
    # [apoio R2.2, R2.4, R5.2 (DUMMY)] Consulta banco DUMMY vazio; não acessa investigações reais.
    @tool
    def consultar_investigacoes(servico: str,limite: int=5,inicio_utc: str='',fim_utc: str='')->dict:
        """Consulta banco DUMMY vazio; não acessa investigações reais."""
        return dict(**base(),servico=servico,quantidade_retornada=0,investigacoes=[])
    # [apoio R2.2, R2.4, R5.2 (DUMMY)] Investiga estados, eventos e logs DUMMY; não acessa Kubernetes.
    @tool
    def investigar_pods(servico: str,pod: str='',inicio_utc: str='',fim_utc: str='')->dict:
        """Investiga estados, eventos e logs DUMMY; não acessa Kubernetes."""
        p=dict(pod=pod or servico+'-dummy',uid='uid-dummy',fase='Running',pod_ready=False,
            em_terminacao=False,containers_prontos=0,total_containers=1,reinicializacoes=2,
            condicoes=[dict(tipo='Ready',status='False',motivo='ContainersNotReady',mensagem='DUMMY: container indisponível.')],
            containers=[dict(nome='app',tipo='aplicacao',pronto=False,reinicializacoes=2,
                atual=dict(estado='waiting',motivo='CrashLoopBackOff',mensagem='DUMMY: nova tentativa pendente.'),
                anterior=dict(estado='terminated',motivo='OOMKilled',codigo_saida=137))],
            eventos_status='ok',eventos=[dict(tipo='Warning',motivo='Unhealthy',mensagem='DUMMY: readiness probe failed',contagem=1,ultimo_em_utc='2026-01-01T00:00:00Z')],
            logs=[dict(container='app',anterior=False,status='ok',texto='2026-01-01T00:00:00Z DUMMY: iniciando worker'),
                dict(container='app',anterior=True,status='ok',texto='2026-01-01T00:00:00Z DUMMY: execução anterior')])
        from kubeinsight.ferramentas.diagnostico import periodo_logs, filtrar_logs_periodo
        periodo=periodo_logs(inicio_utc,fim_utc)
        limites = {**periodo, 'fim_utc': periodo.get('fim_utc', periodo['referencia_utc'])}
        for log in p['logs']:
            log.update(filtrar_logs_periodo(log['texto'], limites))
            log['status']='ok' if log['texto'] else 'sem_linhas_no_periodo'
        return dict(**base(),servico=servico,quantidade=1,pods=[p],parcial=False,erros=[],janela_logs=periodo,
            limitacoes=['DUMMY: logs e eventos fictícios; não representam um incidente real.'])
    return [consultar_pods,consultar_metricas,buscar_erros_historicos,consultar_investigacoes,investigar_pods]
