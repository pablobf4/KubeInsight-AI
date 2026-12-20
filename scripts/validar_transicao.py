"""Compara a versão anterior com o grafo e exercita limites sem acessar um cluster."""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from kubeinsight.academia.demo import ModeloDemo, criar_ferramentas_demo
from kubeinsight.aplicacao.integrador import Conversa
from kubeinsight.aplicacao.protecao import proteger_ferramentas
from kubeinsight.aplicacao.planejamento import criar_pipeline, preparar_requisicao
from kubeinsight.grafos.react import criar_grafo_react
from kubeinsight.infraestrutura.configuracao import Configuracao
from kubeinsight.validacao.analise import VerificadorNLI
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.errors import GraphRecursionError


class ModeloRepetitivo(ModeloDemo):
    def _generate(self, messages, **kwargs):
        acao = dict(name="consultar_pods", args={"servico": "auth"}, id=str(len(messages)))
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="", tool_calls=[acao]))])


def trilha(cfg, pergunta, modelo):
    consulta = criar_pipeline(cfg).invoke(pergunta)
    ferramentas = [f for f in criar_ferramentas_demo()
                   if f.name in ("consultar_pods", "consultar_metricas")]
    grafo = criar_grafo_react(modelo, proteger_ferramentas(ferramentas, consulta))
    pedido = HumanMessage(content=preparar_requisicao(pergunta, consulta))
    nos, chamadas = [], []
    try:
        for evento in grafo.stream({"messages": [pedido]}, {"recursion_limit": 5}, stream_mode="updates"):
            nos.extend(evento)
            for m in evento.get("tools", {}).get("messages", []):
                chamadas.append(m.name)
    except GraphRecursionError:
        return dict(nos=nos, chamadas=chamadas, limite=True)
    return dict(nos=nos, chamadas=chamadas, limite=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--nli", action="store_true")
    parser.add_argument("--openai", action="store_true")
    args = parser.parse_args()
    os.environ["LANGSMITH_TRACING"] = "false"
    verificador = None
    if args.nli:
        import torch
        torch.set_num_threads(3)
        verificador = VerificadorNLI(local_files_only=True)
    modelo = ModeloDemo()
    if args.openai:
        from dotenv import dotenv_values
        from langchain_openai import ChatOpenAI
        chave = os.getenv("OPENAI_API_KEY") or dotenv_values(RAIZ / ".env").get("OPENAI_API_KEY")
        if not chave:
            raise SystemExit("OPENAI_API_KEY ausente")
        modelo = ChatOpenAI(api_key=chave, model="gpt-4o-mini", temperature=0, max_tokens=700,
                            max_retries=0, timeout=30)
    casos = ["Consulte pods e métricas do auth em Homolog", "Consulte erros históricos do auth em Homolog",
             "E as métricas dele?"]
    rel = dict(ferramentas="DUMMY", modelo="gpt-4o-mini" if args.openai else "ModeloDemo",
               nli=verificador.revision if verificador else None, casos=[])
    with TemporaryDirectory() as pasta:
        cfg = Configuracao(raiz=Path(pasta))
        if not args.openai:
            rel["ciclo"] = trilha(cfg, casos[0], modelo)
            rel["limite"] = trilha(cfg, casos[0], ModeloRepetitivo())
            if (not rel["limite"]["limite"] or rel["ciclo"]["nos"] != ["modelo","tools","modelo"]
                    or sorted(rel["ciclo"]["chamadas"]) != ["consultar_metricas", "consultar_pods"]):
                raise RuntimeError("O controle do ciclo ReAct divergiu.")
        for estrategia in (["supervisor"] if args.openai else ["tools", "langgraph", "supervisor"]):
            cfg.estrategia_agente = estrategia
            bot = Conversa(cfg, criar_ferramentas_demo(), modelo, verificador, modelo if args.openai else None)
            for i, pergunta in enumerate(casos[:1] if args.openai else casos):
                r = bot.invoke(pergunta, sessao=f"{estrategia}-{i}")
                v = r.get("validacao", {})
                audit = r.get("auditoria", {})
                linha = dict(estrategia=estrategia, pergunta=pergunta, status=r["status"],
                             rota=r.get("roteamento"), erro=audit.get("tipo_erro_executor") or v.get("erro"),
                             fontes=[t["ferramenta"] for t in r.get("trajetoria", [])],
                             afirmacoes=len(v.get("afirmacoes_com_suporte_estimado", [])),
                             tokens=audit.get("tokens", []))
                print(estrategia, i, linha["status"], linha["erro"], linha["afirmacoes"])
                rel["casos"].append(linha)
    arquivo = "supervisor-openai" if args.openai else "transicao-nli" if args.nli else "transicao-dummy"
    destino = RAIZ / f"artifacts/{arquivo}.json"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf8")
    if args.openai and rel["casos"][0]["erro"]:
        raise SystemExit("Avaliação remota não concluída.")
    if not args.openai:
        for i, linha in enumerate(rel["casos"]):
            base = rel["casos"][i % 3]
            if (sorted(linha["fontes"]) != sorted(base["fontes"]) or any(
                    linha[k] != base[k] for k in ["status", "rota", "afirmacoes"])):
                raise RuntimeError("Divergência na transição. Consulte o artefato.")


if __name__ == "__main__":
    main()
