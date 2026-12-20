"""Fatia LangServe de avaliação. Somente cenários fixos e ferramentas DUMMY."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from fastapi import FastAPI
from langchain_core.runnables import RunnableLambda
from langserve import add_routes
from pydantic import BaseModel, ConfigDict

from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.infraestrutura.configuracao import Configuracao

RAIZ = Path(__file__).resolve().parents[3]
CASOS = {c["id"]: c for c in json.loads((RAIZ / "evaluation/multiagente.json").read_text(encoding="utf8"))}


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Literal["pods", "historico", "mista", "revisao", "recuperacao"]


def executar(entrada: Entrada):
    caso = Entrada.model_validate(entrada).id
    with TemporaryDirectory() as pasta:
        cfg = Configuracao(raiz=Path(pasta), modo="demo", estrategia_agente="supervisor",
                           langsmith_tracing=os.getenv("LANGSMITH_TRACING", "").lower() == "true",
                           langsmith_project="kubeinsight-supervisor-demo")
        bot = criar_conversa(cfg, usar_nli=False)
        if caso == "recuperacao":
            pods = next(f for f in bot.ferramentas if f.name == "consultar_pods")
            original = pods.func
            def falhar_uma_vez(**args):
                pods.func = original
                return {"erro": "Indisponibilidade simulada DUMMY"}
            pods.func = falhar_uma_vez
        r = bot.invoke(CASOS[caso]["pergunta"])
        if caso == "revisao" and r["status"] == "aguardando_aprovacao":
            r = bot.invoke("", decisao=dict(id=r["id"], acao="aprovar"))
        return dict(caso=caso, modo="DUMMY sem NLI", aprovacao_simulada=caso == "revisao",
                    resposta=r["resposta"], status=r["status"], trajetoria=r["trajetoria"],
                    coordenacao=r["coordenacao"], faltantes=r["consultas_faltantes"])


app = FastAPI(title="KubeInsight · avaliação DUMMY")
add_routes(app, RunnableLambda(executar).with_types(input_type=Entrada, output_type=dict),
           path="/supervisor", enabled_endpoints=["invoke", "input_schema", "output_schema"],
           config_keys=())
