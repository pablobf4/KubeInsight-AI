"""Consultas independentes em lote e fluxo de resultados já verificados."""
import uuid
from langchain_core.runnables import RunnableLambda, RunnableParallel

from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.aplicacao.planejamento import criar_pipeline, preparar_imperativamente


# [R1.5, R1.6, R2.3] Cria um Runnable de consulta que usa fachadas e sessões independentes para cada entrada.
def criar_fluxo(config, sessao, *, usar_nli=True):
    # [R1.5, R1.6, R2.3] Monta a conversa da entrada, executa a consulta e retira o objeto interno de histórico da saída.
    def consultar(entrada):
        # Fachadas independentes evitam serializar o lote no lock de uma conversa.
        bot = criar_conversa(config, usar_nli=usar_nli)
        resultado = bot.invoke(entrada['pergunta'], sessao=entrada['sessao'])
        return {k: v for k, v in resultado.items() if k != 'history_output'}

    return RunnableLambda(consultar)


# [R1.5, R1.6, R2.3] Limita o lote e cria identificadores únicos para evitar herdar contexto de outras perguntas.
def entradas_lote(perguntas, sessao):
    perguntas = [p.strip() for p in perguntas if p.strip()]
    if not 1 <= len(perguntas) <= 10:
        raise ValueError('Informe de uma a dez consultas por lote.')
    execucao = uuid.uuid4().hex
    return [dict(pergunta=p, sessao=f'{sessao}:lote:{execucao}:{i}') for i, p in enumerate(perguntas)]


# [R1.5, R1.6, R2.3] Executa até três consultas simultâneas pelo batch de um Runnable e conserva a ordem das entradas.
def executar_lote(config, perguntas, sessao, *, usar_nli=True):
    entradas = entradas_lote(perguntas, sessao)
    return criar_fluxo(config, sessao, usar_nli=usar_nli).batch(entradas, config={'max_concurrency': 3})


# [R1.5, R1.6, R2.3] Cada chunk é uma consulta concluída; não transmite rascunhos do agente.
def acompanhar_lote(config, perguntas, sessao, *, usar_nli=True):
    """Cada chunk é uma consulta concluída; não transmite rascunhos do agente."""
    fluxo = criar_fluxo(config, sessao, usar_nli=usar_nli)
    for entrada in entradas_lote(perguntas, sessao):
        yield from fluxo.stream(entrada)


# [R1.5, R1.6, R2.3] Ramos LCEL independentes produzem o painel comparativo do lote.
def resumir_lote(resultados):
    """Ramos LCEL independentes produzem o painel comparativo do lote."""
    return RunnableParallel(
        estados=RunnableLambda(lambda rs: [dict(
            servico=r.get('escopo', {}).get('servico'), status=r['status'],
            rota=r.get('roteamento'), ferramentas=len(r.get('trajetoria', [])),
        ) for r in rs]),
        totais=RunnableLambda(lambda rs: dict(
            consultas=len(rs), ferramentas=sum(len(r.get('trajetoria', [])) for r in rs),
            esclarecimentos=sum(r['status'] == 'esclarecimento' for r in rs),
        )),
    ).invoke(resultados)


# [R1.5, R1.6, R2.3] Compara duas composições da preparação por regras; esta comparação não executa prompt e LLM.
def comparar_planos(config, pergunta):
    lcel = criar_pipeline(config).invoke(pergunta)
    imperativo = preparar_imperativamente.invoke(dict(pergunta=pergunta, config=config))
    return dict(lcel=lcel.model_dump(), imperativo=imperativo.model_dump(), equivalentes=lcel == imperativo)
