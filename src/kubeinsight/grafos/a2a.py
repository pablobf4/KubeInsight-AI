"""Convenções A2A 0.3 em transporte local. Não expõe um servidor HTTP."""
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from uuid import uuid4

from .governanca import emitir


def cartao(nome, ferramentas):
    return dict(protocolVersion="0.3.0", name=nome, version="1.0.0",
                description=f"Leituras protegidas de {nome}", url=f"local://{nome}",
                capabilities={"streaming": False}, defaultInputModes=["application/json"],
                defaultOutputModes=["application/json"],
                skills=[dict(id=f, name=f, description=f"Executa {f}", tags=[nome]) for f in ferramentas])


def delegar(card, contexto, ferramentas, pedido, executar):
    habilidades = {s["id"] for s in card["skills"]}
    if not ferramentas or not set(ferramentas) <= habilidades:
        raise ValueError("Tarefa incompatível com as habilidades anunciadas.")
    tarefa = dict(kind="task", id=uuid4().hex, contextId=contexto)
    mensagem = dict(kind="message", role="user", messageId=uuid4().hex, contextId=contexto,
                    parts=[dict(kind="data", data={"ferramentas": ferramentas, "pedido": pedido})])
    estados = []

    def atualizar(estado):
        tarefa["status"] = {"state": estado}
        estados.append(estado)
        emitir("tarefa", agente=card["name"], tarefa=tarefa["id"], estado=estado)

    atualizar("submitted")
    with ThreadPoolExecutor(max_workers=1) as fila:
        futuro = fila.submit(copy_context().run, executar, mensagem)
        atualizar("working")
        try:
            referencias = futuro.result()
        except Exception:
            atualizar("failed")
            raise
    tarefa["artifacts"] = [dict(artifactId=uuid4().hex, parts=[
        dict(kind="data", data={"referencias": referencias})])]
    atualizar("completed" if referencias else "failed")
    # A mensagem enviada contém a consulta. Somente os identificadores entram no relatório.
    return dict(cartao=card, mensagem=mensagem["messageId"], tarefa=tarefa, estados=estados)
