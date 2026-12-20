"""Cria o ZIP acadêmico somente com fontes e evidências selecionadas da segunda etapa."""
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
DESTINO = ROOT / "output/kubeinsight-langgraph-multiagent.zip"
ARQUIVOS = [
    "app.py", "pyproject.toml", "requirements*.txt", ".env.example",
    "src/kubeinsight/**/*.py", "tests/test_*.py", "evaluation/*.json",
    "docs/langgraph/*.md", "docs/rubricas.json", "docs/mapa-aplicacao.json",
    "relatorio-video/pdf/pablo_caricio_de_barros_ai-agents_langgraph-multiagent.pdf",
    "artifacts/langgraph/1.6/comparacao.json"
]
ARQUIVOS += [f"artifacts/{nome}.json" for nome in (
    "avaliacao-anterior", "traces-anteriores", "incidente-janela", "homologacao-sanitizada", "homologacao-ampliada", "operacao-homolog",
    "auditores", "checkpoint-humano-dummy", "multiagente-local", "multiagente-langsmith", "traces-langsmith", "padroes-dummy", "pgvector-local", "supabase-local", "supabase-hospedado",
    "supervisor-dummy", "supervisor-openai", "testes-langgraph", "transicao-nli")]
ARQUIVOS += [f"scripts/{nome}.py" for nome in (
    "avaliar_multiagente", "comparar_auditores", "comparar_grafos", "defesa_langgraph", "operacao_homolog",
    "demonstrar_padroes", "demonstrar_supervisor", "pgvector", "relatorio_langgraph",
    "testar", "validar_transicao", "empacotar_langgraph", "preparar_tokenizador")]


def empacotar():
    arquivos = {}
    for padrao in ARQUIVOS:
        encontrados = sorted(ROOT.glob(padrao))
        if not encontrados:
            raise FileNotFoundError(padrao)
        for arquivo in encontrados:
            if arquivo.is_symlink() or not arquivo.resolve().is_relative_to(ROOT):
                raise ValueError(arquivo.name)
            arquivos[arquivo.relative_to(ROOT).as_posix()] = arquivo.read_bytes()
    leia = (ROOT / "README.md").read_text(encoding="utf8").split("### Arquivos da segunda entrega")[0]
    arquivos["README.md"] = (leia.rstrip() + "\n\nAutor: Pablo Caricio de Barros.\n").encode()
    for nome, dados in arquivos.items():
        if re.search(rb"sk-proj-[a-zA-Z0-9_-]{25}|lsv2_pt_[a-zA-Z0-9_-]{25}", dados):
            raise ValueError("Possível credencial em " + nome)
    if re.search(rb"(?m)^(?:OPENAI_API_KEY|LANGSMITH_API_KEY|SUPABASE_DB_URL)=[^\r\n]+", arquivos[".env.example"]):
        raise ValueError("O modelo de configuração precisa estar sem credenciais.")
    DESTINO.parent.mkdir(exist_ok=True)
    with ZipFile(DESTINO, "w", ZIP_DEFLATED) as pacote:
        for nome, dados in arquivos.items():
            pacote.writestr(nome, dados)
    with ZipFile(DESTINO) as pacote:
        if pacote.testzip() or set(pacote.namelist()) != set(arquivos):
            raise RuntimeError("Pacote inválido.")
    print(DESTINO, len(arquivos), "arquivos")


if __name__ == "__main__":
    empacotar()
