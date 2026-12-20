"""Reproduz o roteamento antes/depois no mesmo integrador e o desacordo temporal."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.grafos import supervisor, supervisor_v1
from kubeinsight.infraestrutura.configuracao import Configuracao


def main():
    pergunta = "Consulte pods, erros e investigações do auth em Homolog"
    rel = dict(modo="DUMMY sem NLI", pergunta=pergunta)
    with TemporaryDirectory() as pasta:
        bot = criar_conversa(Configuracao(raiz=Path(pasta), estrategia_agente="supervisor"), usar_nli=False)
        for versao, modulo in [("antes", supervisor_v1), ("depois", supervisor)]:
            with patch.object(supervisor, "criar_supervisor", modulo.criar_supervisor):
                r = bot.invoke(pergunta, sessao=versao)
            c = r["coordenacao"]
            rel[versao] = dict(rota=[e["agente"] for e in c["eventos"]],
                               ferramentas=[e["agent_tool"] for e in c["eventos"] if "agent_tool" in e],
                               leituras=sorted(t["ferramenta"] for t in r["trajetoria"]),
                               faltantes=r["consultas_faltantes"])
        pausa = bot.invoke("Investigue o pod do auth em Homolog")
        r = bot.invoke("", decisao=dict(id=pausa["id"], acao="aprovar"))
        c = r["coordenacao"]
        rel["revisao"] = dict(aprovacao_simulada=True, evidencias=c["evidencias"],
                              consenso=c["consenso_memoria"], conclusao=c["conclusao"], fidelidade=c["fidelidade"])
    if (rel["antes"]["rota"][0] != "kubernetes" or rel["depois"]["rota"][0] != "historico"
            or rel["antes"]["leituras"] != rel["depois"]["leituras"] or rel["depois"]["faltantes"]
            or rel["revisao"]["consenso"]["decisao"] != "nao_priorizar"):
        raise RuntimeError("O redesenho não reproduziu o resultado esperado.")
    destino = RAIZ / "artifacts/padroes-dummy.json"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf8")
    print(destino)


if __name__ == "__main__":
    main()
