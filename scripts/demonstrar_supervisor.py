"""Registra delegações DUMMY e compara a recuperação da mesma falha simulada."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.infraestrutura.configuracao import Configuracao


def executar(raiz, estrategia, pergunta, simular=False):
    cfg = Configuracao(raiz=raiz, modo="demo", estrategia_agente=estrategia)
    bot = criar_conversa(cfg, usar_nli=False)
    if simular:
        pods = next(f for f in bot.ferramentas if f.name == "consultar_pods")
        original = pods.func
        def primeira_falha(**args):
            pods.func = original
            return {"erro": "Falha transitória DUMMY"}
        pods.func = primeira_falha
    r = bot.invoke(pergunta, sessao=estrategia + pergunta)
    if r["status"] == "aguardando_aprovacao":
        # Aprovação automatizada exclusiva desta fixture DUMMY.
        r = bot.invoke("", sessao=estrategia + pergunta, decisao={"id": r["id"], "acao": "aprovar"})
    return dict(pergunta=pergunta, estrategia=estrategia, falha_simulada=simular,
                faltantes=r["consultas_faltantes"], status=r["status"],
                trajetoria=r["trajetoria"], coordenacao=r["coordenacao"])


def main():
    with TemporaryDirectory() as pasta:
        raiz = Path(pasta)
        casos = [executar(raiz, "supervisor", "Consulte pods, métricas, erros e investigações do auth em Homolog"),
                 executar(raiz, "supervisor", "Investigue o pod do auth em Homolog")]
        for estrategia in ("langgraph", "supervisor"):
            casos.append(executar(raiz, estrategia, "Consulte pods e métricas do auth em Homolog", True))
    if (casos[0]["faltantes"] or not casos[1]["coordenacao"]["revisado"]
            or casos[2]["faltantes"] != ["consultar_pods"] or casos[3]["faltantes"]):
        raise RuntimeError("A execução não reproduziu a cobertura esperada.")
    destino = RAIZ / "artifacts" / "supervisor-dummy.json"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps({"modo": "DUMMY sem NLI", "casos": casos},
                                  ensure_ascii=False, indent=2), encoding="utf8")
    print(destino)


if __name__ == "__main__":
    main()
