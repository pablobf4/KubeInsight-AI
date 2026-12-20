"""Estado durável da conversa. Observações e rascunhos ficam no subgrafo efêmero."""
from typing import TypedDict

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command
from datetime import datetime, timezone
import json

from kubeinsight.infraestrutura.budgets import estimar_tokens
from kubeinsight.recuperacao.proveniencia import sanitizar


class Sessao(TypedDict, total=False):
    estrategia: str
    pergunta: str
    selecao: dict | None
    escopo: dict
    turnos: list[list[str]]


def janela(turnos, limite=2500):
    """Preserva os pares completos mais recentes dentro do orçamento."""
    recentes = []
    for pergunta, resumo in reversed(turnos[-100:]):
        custo = estimar_tokens(pergunta) + estimar_tokens(resumo) + 16
        if custo > limite:
            break
        recentes.append([pergunta, resumo])
        limite -= custo
    return recentes[::-1]


def executar_sessao(config, entrada, consultar):
    pasta = config.raiz / "data" / "sessoes"
    pasta.mkdir(parents=True, exist_ok=True)
    pedido = dict(pergunta=entrada["pergunta"], selecao=entrada["escopo"], estrategia=config.estrategia_agente)
    opcoes = {"configurable": {"thread_id": entrada["thread_id"]}}
    limite = min(2500, config.max_input_tokens // 3)
    resultado = {}

    def investigar(estado: Sessao):
        turnos = janela(estado.get("turnos", []), limite)
        mensagens = [m for p, r in turnos for m in (HumanMessage(content=p), AIMessage(content=r))]
        resposta = consultar(estado["pergunta"], estado.get("escopo", {}), estado["selecao"], mensagens)
        resultado.update(resposta)
        resumo = resposta.get("history_output")
        if resumo:
            turnos.append([estado["pergunta"], sanitizar(resumo.content)])
        escopo = resposta.get("escopo") or estado.get("escopo", {})
        return {"escopo": {"tipo": "geral"} if escopo.get("tipo") == "geral" else escopo,
                "turnos": janela(turnos, limite)}

    fluxo = StateGraph(Sessao)
    fluxo.add_edge(START, "investigar")
    fluxo.add_node("investigar", investigar)
    fluxo.add_edge("investigar", END)
    with SqliteSaver.from_conn_string(str(pasta / "langgraph.db")) as banco:
        grafo = fluxo.compile(checkpointer=banco)
        anterior = grafo.get_state(opcoes)
        decisao = entrada.get("decisao")
        pausa = anterior.interrupts[0] if anterior.interrupts else None
        def pendente(item):
            return dict(status="aguardando_aprovacao", id=item.id, autorizacao=item.value,
                        resposta="A investigação pode ler logs. Revise o escopo e autorize antes de continuar.")

        if decisao is not None:
            if (not pausa or config.estrategia_agente != "supervisor" or not isinstance(decisao, dict)
                    or decisao.get("id") != pausa.id or decisao.get("acao") not in pausa.value["acoes"]):
                return dict(status="decisao_invalida", resposta="Decisão inválida ou expirada.")
            pedido = Command(resume={"acao": decisao["acao"], "escopo": pausa.value})
        elif pausa:
            return pendente(pausa)
        elif anterior.next:
            if any(anterior.values.get(k) != v for k, v in pedido.items()):
                raise ValueError("Consulta interrompida. Reenvie a pergunta e seleção anteriores para retomar.")
            pedido = None
        final = grafo.invoke(pedido, opcoes, durability="sync")
        if final.get("__interrupt__"):
            return pendente(final["__interrupt__"][0])
        if decisao is not None:
            registro = dict(id=pausa.id, thread=entrada["thread_id"], data=datetime.now(timezone.utc).isoformat(),
                            acao="rejeitar" if resultado["status"] == "rejeitada" else decisao["acao"],
                            run_id=resultado.get("run_id"), status=resultado["status"])
            with (pasta / "decisoes.jsonl").open("a", encoding="utf8") as arquivo:
                arquivo.write(json.dumps(registro) + "\n")
            resultado["decisao_humana"] = registro
    return resultado
