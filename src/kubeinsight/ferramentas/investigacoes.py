"""Consulta de investigações registradas no SQLite."""

import sqlite3
from datetime import datetime,timezone
from contextlib import closing
from pathlib import Path

from langchain_core.tools import tool


# [R4.3, R5.2] Cria uma ferramenta de consulta a um banco existente.
def criar_ferramenta_investigacoes(caminho_banco: str | Path, *, origem='real'):
    """Cria uma ferramenta de consulta a um banco existente."""
    caminho_banco = Path(caminho_banco).resolve()
    if origem not in ('real','demo'): raise ValueError('Origem inválida.')

    if not caminho_banco.is_file():
        raise FileNotFoundError(
            f"Banco não encontrado: {caminho_banco}"
        )

    uri_banco = caminho_banco.as_uri() + "?mode=ro"

    # [R4.3, R5.2] Consulta investigações registradas para um serviço.
    @tool
    def consultar_investigacoes(
        servico: str,
        limite: int = 5,
        inicio_utc: str = '',
        fim_utc: str = '',
    ) -> dict:
        """Consulta investigações registradas para um serviço.

        Informe o nome do serviço, como auth ou worker-email.
        A ausência de registros não significa ausência de problemas.
        Os horários retornados pelo banco estão em UTC.
        """
        servico = servico.strip().strip("'\"").strip()

        if not servico:
            return {"erro": "Informe o nome do serviço."}

        if not 1 <= limite <= 20:
            return {"erro": "O limite deve estar entre 1 e 20."}
        try:
            inicio=datetime.fromisoformat(inicio_utc.replace('Z','+00:00')) if inicio_utc else None
            fim=datetime.fromisoformat(fim_utc.replace('Z','+00:00')) if fim_utc else None
            if any(v and v.tzinfo is None for v in (inicio,fim)) or (inicio and fim and inicio>fim):raise ValueError()
        except ValueError:return dict(erro='Período inválido; use ISO8601 com fuso.',codigo='recorte_invalido')

        try:
            with closing(sqlite3.connect(uri_banco, uri=True, timeout=5)) as conexao:
                conexao.row_factory = sqlite3.Row
                # Legado não classificado não é apresentado como incidente real.
                tem_origem=conexao.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='investigacoes_origem'").fetchone()
                if not tem_origem:
                    n=conexao.execute('SELECT count(*) FROM investigacoes WHERE servico=?',(servico,)).fetchone()[0]
                    return dict(servico=servico,origem=origem,quantidade_retornada=0,investigacoes=[],
                                registros_sem_origem=n,limite='Legado sem origem não integra o recorte real/demo.',
                                limite_escopo='Este banco permite consultar investigações por serviço, origem e período; não permite separar por ambiente ou aplicação.',
                                consultado_em_utc=datetime.now(timezone.utc).isoformat())
                registros = conexao.execute(
                    """
                    SELECT i.id, i.servico, i.sintoma, i.evidencias, i.criado_em
                    FROM investigacoes i JOIN investigacoes_origem o ON o.investigacao_id=i.id
                    WHERE i.servico = ? AND o.origem = ?
                      AND (? = '' OR julianday(i.criado_em) >= julianday(?))
                      AND (? = '' OR julianday(i.criado_em) <= julianday(?))
                    ORDER BY i.criado_em DESC, i.id DESC
                    LIMIT ?
                    """,
                    (servico, origem, inicio_utc, inicio_utc, fim_utc, fim_utc, limite + 1),
                ).fetchall()

        except sqlite3.Error:
            return {
                "erro": "Não foi possível consultar as investigações."
            }

        return {
            "servico": servico,
            "origem": origem,
            "inicio_utc": inicio_utc or None,
            "fim_utc": fim_utc or None,
            "limite_escopo": "Este banco permite consultar investigações por serviço, origem e período; não permite separar por ambiente ou aplicação.",
            "consultado_em_utc": datetime.now(timezone.utc).isoformat(),
            "quantidade_retornada": min(len(registros), limite),
            "ha_mais_registros": len(registros) > limite,
            "fuso_horario": "UTC",
            "investigacoes": [
                dict(registro)
                for registro in registros[:limite]
            ],
        }

    return consultar_investigacoes
