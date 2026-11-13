"""Executor ReAct alternativo, sobre as mesmas ferramentas protegidas."""
import json

from langchain_classic.agents import AgentType, initialize_agent
from langchain_classic.memory import ConversationBufferMemory
from langchain_core.language_models.fake import FakeListLLM
from langchain_core.tools import Tool


# [R2.2] Adapta argumentos JSON ao contrato de entrada única do ReAct clássico.
def criar_executor_react(config, modelo, ferramentas, consulta, historico, pergunta):
    """Adapta argumentos JSON ao contrato de entrada única do ReAct clássico."""
    adaptadas = []
    # [R2.2] Fecha a ferramenta protegida em uma função de entrada única compatível com ReAct clássico.
    def adaptar(ferramenta):
        # [R2.2] Interpreta Action Input como objeto JSON e delega os argumentos ao contrato protegido.
        def chamar(entrada):
            argumentos = json.loads(entrada)
            if not isinstance(argumentos, dict):
                raise ValueError('A entrada da ferramenta deve ser um objeto JSON.')
            return ferramenta.invoke(argumentos)
        return chamar

    for ferramenta in ferramentas:
        descricao = ferramenta.description + ' Entrada: objeto JSON. Schema: ' + json.dumps(ferramenta.args_schema.model_json_schema(), ensure_ascii=False)
        adaptadas.append(Tool(
            name=ferramenta.name,
            description=descricao.replace('{', '{{').replace('}', '}}'),
            func=adaptar(ferramenta),
        ))
    if config.modo == 'demo':
        respostas = []
        for ferramenta in ferramentas:
            args = dict(servico=consulta.servico)
            if ferramenta.name == 'buscar_erros_historicos':
                args = dict(pergunta=pergunta, aplicacao=consulta.aplicacao,
                            ambiente=consulta.ambiente, inicio_utc=consulta.inicio_utc,
                            fim_utc=consulta.fim_utc)
            elif ferramenta.name == 'consultar_investigacoes':
                args.update(inicio_utc=consulta.inicio_utc, fim_utc=consulta.fim_utc)
            elif ferramenta.name == 'investigar_pods':
                args['pod'] = consulta.pod
                if consulta.inicio_utc or consulta.fim_utc:
                    args.update(inicio_utc=consulta.inicio_utc, fim_utc=consulta.fim_utc)
            respostas.append('Action: ' + ferramenta.name + '\nAction Input: ' + json.dumps(args))
        respostas.append('Final Answer: Consultas DUMMY concluídas; a publicação depende da validação.')
        modelo = FakeListLLM(responses=respostas)
    memoria = ConversationBufferMemory(
        memory_key='chat_history', input_key='input', output_key='output',
    )
    memoria.chat_memory.add_messages(historico)
    return initialize_agent(
        adaptadas, modelo, agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION,
        memory=memoria,
        agent_kwargs={'prefix':
            'Consulte apenas as ferramentas de leitura oferecidas. '
            'Use exatamente o recorte JSON da entrada. Action Input deve ser JSON válido. '
            'Não confirme causas nem saúde completa. Histórico: {chat_history}.'},
        max_iterations=config.max_iteracoes,
        max_execution_time=config.timeout * config.max_iteracoes,
        return_intermediate_steps=True, verbose=False,
    )
