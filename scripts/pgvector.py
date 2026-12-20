"""Valida a integração em Docker ou importa uma geração v2 explicitamente selecionada."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from kubeinsight.persistencia.pgvector import conectar, criar_ferramenta_pgvector, importar


def verificar_conexao():
    """Inspeção somente leitura. Não registrar host, login, senha ou URL."""
    if not os.getenv("SUPABASE_DB_URL"):
        raise SystemExit("SUPABASE_DB_URL ausente. Abra o projeto no Supabase e clique em Connect.")
    try:
        with conectar() as db:
            db.execute("SET TRANSACTION READ ONLY")
            versao, vetor, tabela = db.execute("""
                SELECT current_setting('server_version'),
                       (SELECT extversion FROM pg_extension WHERE extname='vector'),
                       EXISTS(SELECT 1 FROM information_schema.tables
                              WHERE table_schema='kubeinsight' AND table_name='trechos')
            """).fetchone()
            return dict(postgres=versao, pgvector=vetor, tabela_visivel=tabela, tls=bool(db.pgconn.ssl_in_use))
    except Exception as erro:
        raise SystemExit(f"Não foi possível verificar a conexão ({type(erro).__name__}). "
                         "Confira URI, senha e certificado raiz.") from None


def docker(*args, **kwargs):
    return subprocess.check_output(["docker", *args], text=True, **kwargs).strip()


def validar_local(supabase=False):
    senha = secrets.token_hex(24)
    imagem = "supabase/postgres:17.6.1.136" if supabase else "pgvector/pgvector:pg16"
    container = docker("run", "--rm", "-d", "-p", "127.0.0.1::5432", "-e", "POSTGRES_PASSWORD",
                       imagem, env={**os.environ, "POSTGRES_PASSWORD": senha})
    try:
        porta = docker("port", container, "5432/tcp").split(":")[-1]
        os.environ["SUPABASE_DB_URL"] = f"postgresql://postgres:{senha}@127.0.0.1:{porta}/postgres"
        for _ in range(100):
            if subprocess.run(["docker", "exec", container, "pg_isready", "-q", "-h", "127.0.0.1",
                               "-U", "postgres"]).returncode == 0:
                break
            time.sleep(.5)
        else:
            raise TimeoutError("PostgreSQL local não iniciou.")
        validar_dados(imagem, "supabase-local" if supabase else "pgvector-local")
    finally:
        docker("stop", "-t", "5", container)


def validar_dados(imagem, nome, remoto=False):
    import faiss
    import numpy as np
    manifesto = dict(versao="teste-v2", modelo_embeddings="dummy", dimensoes=2)
    indice = faiss.IndexFlatL2(2)
    indice.add(np.array([[0, 0], [1, 0], [2, 0]], dtype="float32"))
    docs = []
    for i, app in enumerate(["outra", "auth", "auth"]):
        refs = [dict(registro_id=f"{i}-{amb}", ambiente=amb, timestamp_utc=f"2026-01-0{i+1}T00:00:00Z")
                for amb in ["Homolog", "Prod"]]
        docs.append(dict(texto=f"Mensagem: fictícia {i}", metadata=dict(
            aplicacao=app, conteudo_id=str(i), referencias=refs, tipo_excecao="DUMMY")))
    importar(manifesto, docs, indice)
    importar(manifesto, docs, indice)

    class Vetor:
        def embed_query(self, texto):
            return [0., 0.]

    ferramenta = criar_ferramenta_pgvector("teste-v2", "dummy", Vetor())
    pedido = dict(pergunta="erro", aplicacao="auth", ambiente="Homolog")
    todos = ferramenta.invoke(pedido)["evidencias"]
    periodo = ferramenta.invoke(dict(pedido, inicio_utc="2026-01-03T00:00:00Z"))["evidencias"]
    if ([e["conteudo_id"] for e in todos] != ["1", "2"] or len(periodo) != 1
            or [r["registro_id"] for r in periodo[0]["referencias"]] != ["2-Homolog"]):
        raise RuntimeError("Falha no ranking ou isolamento.")
    detalhes = verificar_conexao()
    if not detalhes["pgvector"] or not detalhes["tabela_visivel"]:
        raise RuntimeError("Extensão ou tabela ausente após a importação.")
    rel = dict(servidor=imagem, ambiente="Supabase hospedado" if remoto else "Docker local", conexao=detalhes, origem="DUMMY",
               importacoes=2, ordem=[e["conteudo_id"] for e in todos], recorte=periodo)
    destino = RAIZ / "artifacts" / (nome + ".json")
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf8")
    print("PGVector validado.")
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--validar-docker", action="store_true")
    grupo.add_argument("--validar-supabase-local", action="store_true")
    grupo.add_argument("--validar-supabase-dummy", action="store_true")
    grupo.add_argument("--verificar-conexao", action="store_true")
    grupo.add_argument("--importar-v2", type=Path)
    args = parser.parse_args()
    if args.validar_docker or args.validar_supabase_local:
        validar_local(args.validar_supabase_local)
    elif args.validar_supabase_dummy:
        from dotenv import load_dotenv
        from urllib.parse import urlsplit
        load_dotenv(RAIZ / ".env")
        host = urlsplit(os.environ.get("SUPABASE_DB_URL", "")).hostname or ""
        if not host.endswith((".pooler.supabase.com", ".supabase.co")) or not verificar_conexao()["tls"]:
            raise SystemExit("Confira o servidor Supabase e o TLS.")
        validar_dados("Supabase", "supabase-hospedado", remoto=True)
    elif args.verificar_conexao:
        from dotenv import load_dotenv
        load_dotenv(RAIZ / ".env")
        print(json.dumps(verificar_conexao(), ensure_ascii=False))
    else:
        from dotenv import load_dotenv
        from kubeinsight.recuperacao.indice import ler_geracao
        load_dotenv(RAIZ / ".env")
        manifesto, documentos, indice = ler_geracao(args.importar_v2)
        importar(manifesto, documentos, indice)
        print("KUBEINSIGHT_PG_GENERATION=" + manifesto["versao"])
        print("KUBEINSIGHT_EMBEDDING_MODEL=" + manifesto["modelo_embeddings"])
