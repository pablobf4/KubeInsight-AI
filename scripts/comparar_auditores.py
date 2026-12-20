"""Benchmark local. Uma implementação por processo, sem modelo, arquivos .env ou APIs."""
import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from kubeinsight.grafos.fidelidade import conferir_cobertura, conferir_escopo, decidir


def executar_crew():
    from crewai.flow.flow import Flow, listen, start

    class AuditorFlow(Flow):
        @start()
        def escopo(self):
            return conferir_escopo(self.state["pedido"], self.state["saida"])

        @listen(escopo)
        def cobertura(self, falhas):
            return falhas + conferir_cobertura(self.state["pedido"], self.state["saida"])

        @listen(cobertura)
        def decisao(self, falhas):
            return dict(decisao=decidir(falhas), falhas=falhas)

    return lambda entrada: AuditorFlow().kickoff(inputs=entrada)


def medir(nome):
    if nome == "langgraph":
        from kubeinsight.grafos.auditor import criar_auditor
        executar = lambda entrada: criar_auditor().invoke(entrada)
    else:
        executar = executar_crew()
    casos = json.loads((RAIZ / "evaluation/fidelidade.json").read_text(encoding="utf8"))
    tempos, resultados = [], []
    for rodada in range(4):
        for caso in casos:
            entrada = {k: caso[k] for k in ("pedido", "saida")}
            inicio = perf_counter_ns()
            r = executar(entrada)
            if rodada:
                tempos.append((perf_counter_ns() - inicio) / 1e6)
            if r["decisao"] != caso["esperado"]:
                raise RuntimeError(f"{nome} divergiu em {caso['id']}")
            if rodada == 1:
                resultados.append(dict(id=caso["id"], decisao=r["decisao"], falhas=r["falhas"]))
    return dict(versao=version(nome), mediana_ms=round(median(tempos), 3), execucoes=len(tempos),
                metodo="Instância nova por caso, uma rodada de aquecimento e três medidas",
                chamadas_llm=0, resultados=resultados)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--crew-python", type=Path, default=RAIZ / "data/crew/Scripts/python.exe")
    parser.add_argument("--interno", choices=["crewai", "langgraph"])
    args = parser.parse_args()
    if args.interno:
        Path("resultado.json").write_text(json.dumps(medir(args.interno)), encoding="utf8")
        return
    rel = {}
    for nome, python in [("langgraph", sys.executable), ("crewai", args.crew_python.resolve())]:
        with TemporaryDirectory() as pasta:
            env = {k: v for k, v in os.environ.items() if k.upper() in {
                "TEMP", "TMP", "SYSTEMROOT", "PATH", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "WINDIR"}}
            env.update(CREWAI_DISABLE_TELEMETRY="true", OTEL_SDK_DISABLED="true",
                       LANGSMITH_TRACING="false", PYTHONUTF8="1", CREWAI_STORAGE_DIR=pasta)
            subprocess.run([str(python), str(Path(__file__).resolve()), "--interno", nome],
                           cwd=pasta, env=env, check=True, stdout=subprocess.DEVNULL, timeout=150)
            rel[nome] = json.loads((Path(pasta) / "resultado.json").read_text(encoding="utf8"))
            print(nome, rel[nome]["mediana_ms"], "ms")
    if rel["langgraph"]["resultados"] != rel["crewai"]["resultados"]:
        raise RuntimeError("Os auditores divergiram nos motivos.")
    (RAIZ / "artifacts").mkdir(exist_ok=True)
    (RAIZ / "artifacts/auditores.json").write_text(json.dumps(rel, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
