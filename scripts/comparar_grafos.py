"""Comparação offline pareada com sessões isoladas e uma rodada de aquecimento."""
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from kubeinsight.academia.avaliacao import medir_trajetoria
from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.infraestrutura.configuracao import Configuracao


def medir(bot, caso, rodada):
    inicio = perf_counter()
    r = bot.invoke(caso["pergunta"], sessao=f"{rodada}-{caso['id']}")
    ms = round(1000 * (perf_counter() - inicio), 2)
    audit = r["auditoria"]
    return dict(caso=caso["id"], rodada=rodada, estrategia=r["estrategia_agente"],
                ms=ms, plano=r["plano"], chamadas=[t["ferramenta"] for t in r["trajetoria"]],
                erro=audit["tipo_erro_executor"], faltantes=r["consultas_faltantes"],
                entrada_estimada=audit["tokens_entrada_estimados"], metodo=audit["contagem_metodo"],
                **medir_trajetoria(r, caso))


def resumir(linhas):
    return dict(execucao_total=len(linhas), mediana_ms=round(median(x["ms"] for x in linhas), 2),
                chamadas=sum(len(x["chamadas"]) for x in linhas),
                entrada_estimada=sum(x["entrada_estimada"] for x in linhas),
                trajetorias_ok=sum(x["ferramentas_corretas"] and x["argumentos_corretos"]
                                   and not x["faltantes"] and not x["erro"] for x in linhas),
                fatos=sum(x["cobertura"]["n"] for x in linhas),
                esperados=sum(x["cobertura"]["denominador"] for x in linhas),
                proibidas=sum(x["conclusoes_proibidas"] for x in linhas))


def main():
    dados = json.loads((RAIZ / "evaluation/trajetorias_v1.json").read_text(encoding="utf8"))
    estrategias = ["langgraph", "plan_execute"]
    linhas = []
    with TemporaryDirectory() as pasta:
        bots = {e: criar_conversa(Configuracao(raiz=Path(pasta) / e, modo="demo",
                                               estrategia_agente=e), usar_nli=False) for e in estrategias}
        for bot in bots.values():
            medir(bot, dados["casos"][0], 0)
        for rodada in range(1, 5):
            for i, caso in enumerate(dados["casos"]):
                for e in (estrategias if (i + rodada) % 2 else estrategias[::-1]):
                    linhas.append(medir(bots[e], caso, rodada))
    resumo = {e: resumir([x for x in linhas if x["estrategia"] == e]) for e in estrategias}
    saida = RAIZ / "artifacts/langgraph/1.6/comparacao.json"
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(dict(dataset=dados["versao"], modo="DUMMY sem NLI",
                                     resumo=resumo, execucoes=linhas), indent=2, ensure_ascii=False),
                     encoding="utf8")
    print(json.dumps(resumo, indent=2))
    if any(x["trajetorias_ok"] != x["execucao_total"] for x in resumo.values()):
        raise SystemExit("Há trajetórias incompletas. Confira o relatório.")


if __name__ == "__main__":
    main()
