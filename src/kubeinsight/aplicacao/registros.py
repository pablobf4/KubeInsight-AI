"""Registro local de investigações do usuário e consulta natural parametrizada."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from kubeinsight.aplicacao.planejamento import criar_pipeline
from kubeinsight.ferramentas.investigacoes import criar_ferramenta_investigacoes
from kubeinsight.recuperacao.proveniencia import sanitizar


# [R4.3] Separa registros locais DUMMY e reais do banco legado de investigações.
def caminho_registros(config):
    # Não modifica o banco legado nem mistura registros DUMMY com os reais.
    return config.raiz / 'data' / 'investigacoes_usuario' / (config.modo + '.db')


# [R4.3] Valida e grava relato sanitizado em transação SQLite; registro do usuário não confirma uma causa.
def registrar_investigacao(config, servico, sintoma, evidencias):
    if servico not in config.servicos or not sintoma.strip() or not evidencias.strip():
        raise ValueError('Informe um serviço configurado, sintoma e evidências.')
    if len(sintoma) > 1000 or len(evidencias) > 6000:
        raise ValueError('Limite de mil caracteres para sintoma e seis mil para evidências.')
    banco = caminho_registros(config)
    banco.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(banco)) as conexao, conexao:
        conexao.executescript(
            'CREATE TABLE IF NOT EXISTS investigacoes(id INTEGER PRIMARY KEY,servico TEXT,sintoma TEXT,evidencias TEXT,criado_em TEXT);'
            'CREATE TABLE IF NOT EXISTS investigacoes_origem(investigacao_id INTEGER PRIMARY KEY,origem TEXT NOT NULL);'
        )
        cursor = conexao.execute('INSERT INTO investigacoes(servico,sintoma,evidencias,criado_em) VALUES (?,?,?,?)',
                                (servico, sanitizar(sintoma), sanitizar(evidencias), datetime.now(timezone.utc).isoformat()))
        conexao.execute('INSERT INTO investigacoes_origem VALUES (?,?)', (cursor.lastrowid, config.modo))
        return dict(id=cursor.lastrowid, servico=servico, origem=config.modo)


# [R4.3] Extrai entidades da pergunta e chama SELECT parametrizado sem aceitar SQL livre do usuário.
def consultar_registros(config, pergunta):
    consulta = criar_pipeline(config).invoke(pergunta)
    ferramenta = criar_ferramenta_investigacoes(caminho_registros(config), origem=config.modo)
    resultado = ferramenta.invoke(dict(servico=consulta.servico, inicio_utc=consulta.inicio_utc, fim_utc=consulta.fim_utc))
    return dict(consulta=consulta.model_dump(), resultado=resultado)
