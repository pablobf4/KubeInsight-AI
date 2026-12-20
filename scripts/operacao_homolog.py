"""Serviço local com uma única consulta operacional por serviço permitido."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import sys
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
HOST, PORT = "127.0.0.1", 8765
TOKEN = ROOT / ".venv" / "operacao.token"
PROJECT = "kubeinsight-operacao-homolog"
TARGETS = {"servico-a": "auth", "servico-b": "api", "servico-c": "pesquisa-preco"}
CONTEXT = "homolog-licitasoft_cluster"


class Pedido(BaseModel):
    model_config = ConfigDict(extra="forbid")
    servico: Literal["servico-a", "servico-b", "servico-c"]


def sanitizar(obs, alias, sal):
    if "erro" in obs:
        return {"erro": "Leitura indisponível."}
    pods = []
    for p in obs["pods"]:
        item = {k: p[k] for k in ("fase", "status_ausente", "pod_ready", "em_terminacao",
                "containers_prontos", "total_containers", "reinicializacoes", "coletado_em",
                "janela", "idade_segundos", "amostra_antiga") if k in p}
        item["pod"] = "pod-" + hashlib.sha256((sal + p["pod"]).encode()).hexdigest()[:12]
        if "containers" in p:
            item["containers"] = [dict(nome=f"container-{i}", cpu_milicores=c["cpu_milicores"],
                                       memoria_mib=c["memoria_mib"]) for i, c in enumerate(p["containers"])]
        else:
            item["servico"] = alias
        pods.append(item)
    return dict(pods=pods, quantidade=len(pods), filtro_servico=alias,
                consultado_em_utc=obs["consultado_em_utc"], contexto="homolog", namespace="isolado")


def restringir(tool, alias, sal):
    original = tool.func

    def consultar(servico=""):
        if servico != alias:
            return {"erro": "Serviço fora do escopo."}
        try:
            return sanitizar(original(servico=TARGETS[alias]), alias, sal)
        except Exception:
            return {"erro": "Falha de leitura."}

    tool.func = consultar
    tool.description = "Leitura de " + tool.name + " do serviço solicitado."
    return tool


def preparar():
    from dotenv import dotenv_values
    d = dotenv_values(ROOT / ".env", interpolate=False)
    if d.get("KUBEINSIGHT_CONTEXT") != CONTEXT or d.get("KUBEINSIGHT_NAMESPACE") != "default":
        raise RuntimeError("Configuração diferente da homologação autorizada.")
    for key in ("OPENAI_API_KEY", "LANGSMITH_API_KEY", "LANGSMITH_WORKSPACE_ID"):
        os.environ[key] = d[key]
    os.environ.update(HF_HUB_OFFLINE="1", PYTHON_DOTENV_DISABLED="1", LANGSMITH_TRACING="false",
                      LANGCHAIN_TRACING_V2="false", LANGSMITH_HIDE_INPUTS="true",
                      LANGSMITH_HIDE_OUTPUTS="true", LANGSMITH_ENDPOINT="https://api.smith.langchain.com")
    from kubeinsight.aplicacao.integrador import Conversa
    from kubeinsight.infraestrutura.configuracao import Configuracao
    from kubeinsight.ferramentas.kubernetes import criar_ferramentas_kubernetes
    from kubeinsight.validacao.analise import VerificadorNLI
    from langchain_openai import ChatOpenAI
    import torch
    torch.set_num_threads(3)
    nli = VerificadorNLI(local_files_only=True)
    modelo = ChatOpenAI(model="gpt-4o-mini", base_url="https://api.openai.com/v1",
                        temperature=0, max_retries=0, timeout=35, max_tokens=1200)

    def executar(alias):
        with tempfile.TemporaryDirectory() as pasta:
            cfg = Configuracao(raiz=Path(pasta), modo="real", contexto="homolog", namespace="isolado",
                                servicos={alias: "Aplicacao"}, ambientes=["Homolog"], estrategia_agente="supervisor",
                                langsmith_tracing=True, langsmith_project=PROJECT)
            cfg.validar()
            tools = criar_ferramentas_kubernetes(CONTEXT, "default", timeout=12)
            sal = secrets.token_hex(16)
            fs = [restringir(t, alias, sal) for t in tools if t.name in {"consultar_pods", "consultar_metricas"}]
            bot = Conversa(cfg, fs, modelo, nli, modelo)
            r = bot.invoke(f"Consulte pods e métricas do {alias} em Homolog", sessao=str(uuid.uuid4()))
            return dict(trace_id=r["langsmith_trace_id"], status=r["status"], resposta=r["resposta"],
                        rota=[e["agente"] for e in (r.get("coordenacao") or {}).get("eventos", [])],
                        passos=[(t["ferramenta"], t["status"]) for t in r.get("trajetoria", [])],
                        faltantes=r.get("consultas_faltantes"), nli=r.get("validacao", {}).get("status"))
    return executar


def criar_api(executar, segredo, encerrar):
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    ocupado = threading.Lock()
    inicio = datetime.now(timezone.utc).isoformat()

    def autenticar(valor):
        if not secrets.compare_digest(valor.encode(), ("Bearer " + segredo).encode()):
            raise HTTPException(401, "Acesso negado.")

    @api.get("/saude")
    def saude():
        return dict(aplicacao="KubeInsight", ambiente="Homolog", inicio=inicio, ocupado=ocupado.locked())

    @api.post("/consultar")
    def consultar(pedido: Pedido, authorization: str = Header("")):
        autenticar(authorization)
        if not ocupado.acquire(False):
            raise HTTPException(409, "Consulta em curso.")
        try:
            return executar(pedido.servico)
        except Exception:
            raise HTTPException(503, "Falha na consulta.") from None
        finally:
            ocupado.release()

    @api.post("/encerrar")
    def parar(authorization: str = Header("")):
        autenticar(authorization)
        encerrar()
        return {"encerrando": True}
    return api


def servir():
    import uvicorn
    if not TOKEN.parent.is_dir():
        raise SystemExit("Crie o ambiente .venv do projeto.")
    with socket.socket() as sock:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind((HOST, PORT))
        executar = preparar()
        segredo = secrets.token_urlsafe(32)
        api = criar_api(executar, segredo, lambda: setattr(server, "should_exit", True))
        server = uvicorn.Server(uvicorn.Config(api, host=HOST, port=PORT, access_log=False, proxy_headers=False))
        TOKEN.write_text(segredo, encoding="ascii")
        try:
            server.run(sockets=[sock])
        finally:
            if TOKEN.exists() and TOKEN.read_text(encoding="ascii") == segredo:
                TOKEN.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("acao", choices=["servir", "saude", "encerrar", *TARGETS])
    acao = parser.parse_args().acao
    if acao == "servir":
        servir()
    else:
        import httpx
        with httpx.Client(base_url=f"http://{HOST}:{PORT}", timeout=180, trust_env=False) as client:
            if acao == "saude":
                resp = client.get("/saude")
            else:
                client.headers["Authorization"] = "Bearer " + TOKEN.read_text(encoding="ascii")
                resp = client.post("/encerrar") if acao == "encerrar" else client.post("/consultar", json={"servico": acao})
            resp.raise_for_status()
            print(json.dumps(resp.json()))
