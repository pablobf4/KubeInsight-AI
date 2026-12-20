"""Índice versionado por geração e modelo, em schema privado PostgreSQL."""
from datetime import datetime, timezone
import json
import os

from langchain_core.documents import Document
from langchain_core.tools import tool
import psycopg
from psycopg.types.json import Jsonb

from kubeinsight.recuperacao.evidencias import recuperar_evidencias


def conectar():
    url = os.environ["SUPABASE_DB_URL"]
    parametros = psycopg.conninfo.conninfo_to_dict(url)
    local = parametros.get("host") in {"127.0.0.1", "localhost", "::1"}
    return psycopg.connect(url, connect_timeout=10, prepare_threshold=None,
                           sslmode="disable" if local else "verify-full")


def importar(manifesto, documentos, indice):
    if not documentos or indice.ntotal != len(documentos) or indice.d != manifesto["dimensoes"]:
        raise ValueError("Índice vazio ou incompatível.")
    with conectar() as db:
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")
        db.execute("CREATE SCHEMA IF NOT EXISTS kubeinsight")
        db.execute("REVOKE ALL ON SCHEMA kubeinsight FROM PUBLIC")
        db.execute("SET LOCAL search_path = pg_catalog, extensions, public")
        db.execute("""CREATE TABLE IF NOT EXISTS kubeinsight.trechos (
            geracao text NOT NULL, modelo text NOT NULL, aplicacao text NOT NULL,
            conteudo_id text NOT NULL, texto text NOT NULL, metadados jsonb NOT NULL,
            vetor vector NOT NULL, PRIMARY KEY (geracao, modelo, aplicacao, conteudo_id))""")
        with db.cursor() as cursor:
            for i, doc in enumerate(documentos):
                meta = doc["metadata"]
                if not meta["referencias"]:
                    raise ValueError("Trecho sem proveniência.")
                cursor.execute("""INSERT INTO kubeinsight.trechos VALUES (%s,%s,%s,%s,%s,%s,%s::vector)
                                  ON CONFLICT DO NOTHING""",
                               (manifesto["versao"], manifesto["modelo_embeddings"], meta["aplicacao"],
                                meta["conteudo_id"], doc["texto"], Jsonb(meta),
                                json.dumps(indice.reconstruct(i).tolist(), allow_nan=False)))


def buscar(geracao, modelo, vetor, aplicacao, ambiente, inicio=None, fim=None):
    with conectar() as db:
        db.execute("SET TRANSACTION READ ONLY")
        db.execute("SET LOCAL TIME ZONE 'UTC'")
        db.execute("SET LOCAL search_path = pg_catalog, extensions, public")
        db.execute("SET LOCAL statement_timeout = '15s'")
        if not db.execute("""SELECT 1 FROM kubeinsight.trechos WHERE geracao=%s AND modelo=%s
                             AND vector_dims(vetor)=%s LIMIT 1""", (geracao, modelo, len(vetor))).fetchone():
            raise ValueError("Geração ou modelo incompatível.")
        rows = db.execute("""
            SELECT texto, metadados - 'referencias', rec.refs, vetor <-> %s::vector AS distancia
            FROM kubeinsight.trechos
            CROSS JOIN LATERAL (
              SELECT jsonb_agg(r) AS refs FROM jsonb_array_elements(metadados->'referencias') r
              WHERE (%s='' OR r->>'ambiente'=%s)
                AND (%s::timestamptz IS NULL OR (r->>'timestamp_utc')::timestamptz >= %s)
                AND (%s::timestamptz IS NULL OR (r->>'timestamp_utc')::timestamptz <= %s)
            ) rec
            WHERE geracao=%s AND modelo=%s AND aplicacao=%s AND rec.refs IS NOT NULL
            ORDER BY distancia, conteudo_id LIMIT 8""",
            (json.dumps(vetor, allow_nan=False), ambiente, ambiente, inicio, inicio, fim, fim,
             geracao, modelo, aplicacao)).fetchall()
    return [(Document(page_content=texto, metadata={**meta, "referencias": refs}), distancia)
            for texto, meta, refs, distancia in rows]


def criar_ferramenta_pgvector(geracao, modelo, embeddings):
    @tool
    def buscar_erros_historicos(pergunta: str, aplicacao: str = "", ambiente: str = "",
                                inicio_utc: str = "", fim_utc: str = "") -> dict:
        """Busca ocorrências históricas PGVector no recorte autorizado de aplicação e ambiente."""
        try:
            inicio, fim = [datetime.fromisoformat(x) if x else None for x in (inicio_utc, fim_utc)]
        except ValueError:
            return {"erro": "Data histórica inválida. Use ISO 8601 com fuso.", "codigo": "recorte_invalido"}
        if (not aplicacao.strip() or not pergunta.strip() or any(x and not x.tzinfo for x in (inicio, fim))
                or inicio and fim and inicio > fim):
            return {"erro": "Escopo histórico inválido.", "codigo": "recorte_invalido"}
        resultados = buscar(geracao, modelo, embeddings.embed_query(pergunta), aplicacao, ambiente, inicio, fim)
        retorno = recuperar_evidencias(resultados, [d for d, _ in resultados], aplicacao, ambiente)
        retorno.update(pergunta=pergunta, origem="PGVector", indice_versao=geracao,
                       consultado_em_utc=datetime.now(timezone.utc).isoformat(),
                       inicio_utc=inicio_utc or None, fim_utc=fim_utc or None,
                       score_significado="Distância euclidiana L2, não é probabilidade.")
        return retorno
    return buscar_erros_historicos
