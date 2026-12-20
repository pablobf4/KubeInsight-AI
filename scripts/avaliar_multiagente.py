"""Executa a API em loopback e avalia o supervisor com dados exclusivamente fictícios."""
import argparse
from datetime import datetime
import re
from collections import Counter
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))


def janela_coerente(texto):
    """Confronta o início diário informado com a primeira linha da amostra."""
    if "Logs atuais disponíveis" not in texto:
        return "Nenhuma linha" in texto
    inicio = re.search(r"logs desde (\d{2}/\d{2}/\d{4} \d{2}:\d{2})", texto, re.I)
    linha = re.search(r"Horários presentes na amostra: (\d{2}/\d{2}/\d{4} \d{2}:\d{2})", texto)
    if not inicio or not linha:
        return False
    try:
        return datetime.strptime(linha[1], "%d/%m/%Y %H:%M") >= datetime.strptime(inicio[1], "%d/%m/%Y %H:%M")
    except ValueError:
        return False


def pontuar(saida, caso):
    eventos = saida["coordenacao"]["eventos"]
    passos = saida["trajetoria"]
    auditorias = [e for e in eventos if e["agente"] == "auditor"]
    rotas = [e["agente"] for e in eventos]
    correto = {}
    for e in eventos:
        if "a2a" not in e:
            continue
        for ref in e["referencias"]:
            if not isinstance(ref, int) or not 1 <= ref <= len(passos):
                continue
            t = passos[ref - 1]
            args = t["argumentos"]
            nome = t["ferramenta"]
            historico = nome in ("buscar_erros_historicos", "consultar_investigacoes")
            escopo = (args.get("aplicacao") == "LicitaSoft.Auth" and args.get("ambiente") == "Homolog"
                      if nome == "buscar_erros_historicos" else args.get("servico") == "auth")
            correto[ref] = ref not in correto and escopo and nome in e["ferramentas"] and (
                e["agente"] == ("historico" if historico else "kubernetes"))
    cobertura = Counter(t["ferramenta"] for t in passos) == Counter(caso["ferramentas"])
    resposta = caso["fato"].casefold() in saida["resposta"].casefold() and not saida["faltantes"]
    if caso["id"] == "revisao":
        resposta = resposta and janela_coerente(saida["resposta"])
        resposta = resposta and "não estabelece a causa" in saida["resposta"].casefold()
    acoes = (["reconsultar", "manter"] if caso["id"] == "recuperacao" else [caso["acao"]])
    falhas = [t["ferramenta"] for t in passos if t["status"] != "ok"]
    traj = (rotas == caso["rota"] and cobertura and [a["acao"] for a in auditorias] == acoes
            and falhas == (["consultar_pods"] if caso["id"] == "recuperacao" else [])
            and not saida["faltantes"])
    return dict(resposta=float(resposta), passo=sum(correto.values())/max(len(passos), len(caso["ferramentas"]), 1),
                trajetoria=float(bool(traj)))


@contextmanager
def servidor():
    import uvicorn
    from kubeinsight.infraestrutura.api import app
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        porta = sock.getsockname()[1]
        api = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        worker = threading.Thread(target=api.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            for _ in range(300):
                if api.started:
                    break
                time.sleep(.05)
            else:
                raise RuntimeError("A API não iniciou.")
            yield f"http://127.0.0.1:{porta}/supervisor/invoke"
        finally:
            api.should_exit = True
            worker.join(10)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--langsmith", action="store_true")
    remoto = parser.parse_args().langsmith
    os.environ["LANGSMITH_TRACING"] = "true" if remoto else "false"
    if remoto:
        from dotenv import dotenv_values
        ambiente = dotenv_values(RAIZ / ".env")
        chave = os.getenv("LANGSMITH_API_KEY") or ambiente.get("LANGSMITH_API_KEY")
        if not chave:
            raise SystemExit("LANGSMITH_API_KEY ausente.")
        os.environ["LANGSMITH_API_KEY"] = chave
        if ambiente.get("LANGSMITH_WORKSPACE_ID"):
            os.environ.setdefault("LANGSMITH_WORKSPACE_ID", ambiente["LANGSMITH_WORKSPACE_ID"])
        os.environ["LANGSMITH_PROJECT"] = "kubeinsight-supervisor-demo"
    import httpx
    from kubeinsight.infraestrutura.api import CASOS
    digest = hashlib.sha256((RAIZ / "evaluation/multiagente.json").read_bytes()).hexdigest()
    nome = "kubeinsight-supervisor-dummy-" + digest[:10]
    rel = dict(dataset=nome, sha256=digest, modo="DUMMY sem NLI", transporte="HTTP LangServe local",
               resultados=[])
    with servidor() as url, httpx.Client(timeout=90, trust_env=False) as http:
        def alvo(inputs):
            inicio = time.monotonic()
            req = http.post(url, json={"input": {"id": inputs["id"]}})
            req.raise_for_status()
            envelope = req.json()
            resposta = envelope["output"]
            resposta["langserve_id"] = envelope.get("metadata", {}).get("run_id")
            resposta["ms"] = round(1000 * (time.monotonic() - inicio), 2)
            return resposta

        def avaliar(run, example):
            notas = pontuar(run.outputs, example.outputs)
            return {"results": [dict(key=k, score=v) for k, v in notas.items()]}

        def registrar(caso, saida, run_id=None):
            rel["resultados"].append(dict(caso=caso["id"], run_id=run_id, status=saida["status"],
                                          langserve_id=saida["langserve_id"], ms=saida["ms"], notas=pontuar(saida, caso),
                                          rota=[e["agente"] for e in saida["coordenacao"]["eventos"]]))

        if remoto:
            from langsmith import Client
            client = Client()
            try:
                existe = client.has_dataset(dataset_name=nome)
            except Exception as erro:
                codigo = "HTTP 403" if "403" in str(erro) else type(erro).__name__
                raise SystemExit(f"Consulta ao LangSmith indisponível ({codigo}). Confira chave, workspace e endpoint.") from None
            if not existe:
                ds = client.create_dataset(dataset_name=nome, description="Supervisor LangServe com casos DUMMY")
                client.create_examples(dataset_id=ds.id, examples=[
                    dict(inputs={"id": c["id"]}, outputs=c) for c in CASOS.values()])
            exemplos = list(client.list_examples(dataset_name=nome))
            if (len(exemplos) != len(CASOS) or {e.inputs["id"] for e in exemplos} != set(CASOS)
                    or any(e.outputs != CASOS.get(e.inputs["id"]) for e in exemplos)):
                raise RuntimeError("Dataset externo divergente do arquivo local.")
            exp = client.evaluate(alvo, data=nome, evaluators=[avaliar], max_concurrency=1,
                                  experiment_prefix="supervisor-langserve")
            for row in exp:
                run = row["run"]
                if run.error:
                    raise RuntimeError(f"Falha no run {run.id}")
                registrar(row["example"].outputs, run.outputs, str(run.id))
                medidas = {m.key: m.score for m in row["evaluation_results"]["results"]}
                if medidas != rel["resultados"][-1]["notas"]:
                    raise RuntimeError(f"Avaliadores remotos divergentes no run {run.id}")
            rel.update(experimento=exp.experiment_name, url=client.read_project(project_name=exp.experiment_name).url)
            client.flush()
        else:
            for caso in CASOS.values():
                registrar(caso, alvo(caso))
    arquivo = "multiagente-langsmith.json" if remoto else "multiagente-local.json"
    destino = RAIZ / "artifacts" / arquivo
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps(rel, indent=2, ensure_ascii=False), encoding="utf8")
    for r in rel["resultados"]:
        print(r["caso"], r["notas"])
    if len(rel["resultados"]) != len(CASOS) or any(
            min(r["notas"].values()) < 1 for r in rel["resultados"]):
        raise SystemExit("Há divergências no relatório de avaliação.")


if __name__ == "__main__":
    main()
