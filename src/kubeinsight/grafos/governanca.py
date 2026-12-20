"""Controle local de execução, eventos públicos e autorização de leituras detalhadas."""
from contextlib import closing, contextmanager
from contextvars import ContextVar
import sqlite3

from langgraph.types import interrupt


canal = ContextVar("canal_supervisor", default=None)


def emitir(etapa, **dados):
    enviar = canal.get()
    if enviar:
        enviar({"etapa": etapa, **dados})


@contextmanager
def reservar(pasta, thread_id):
    """Lock por conversa liberado pelo SQLite inclusive se o processo terminar."""
    pasta.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(pasta / f"{thread_id}.db", timeout=0)) as banco:
        try:
            banco.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as erro:
            if erro.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            yield False
        else:
            yield True


def autorizar(consulta, config):
    acoes = ["aprovar", "rejeitar"]
    if not getattr(consulta, "pod", True):
        acoes.append("somente_pods")
    dados = dict(**consulta.model_dump(), modo=config.modo, namespace=config.namespace,
                 contexto=config.contexto, acoes=acoes)
    decisao = interrupt(dados)
    if decisao["escopo"] != dados or decisao["acao"] not in acoes:
        return "rejeitar"
    return decisao["acao"]
