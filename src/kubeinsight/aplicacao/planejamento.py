"""Preparação tipada da consulta: LCEL e alternativa imperativa equivalentes."""
import json

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableLambda, chain

from kubeinsight.dominio.consultas import Consulta, extrair_consulta


# [R1.3, R1.4, R1.6, R3.5] Normaliza, extrai entidades, interpreta JSON e valida o contrato final.
def criar_pipeline(config, contexto=None, escopo=None):
    """Normaliza, extrai entidades, interpreta JSON e valida o contrato final."""
    # [R1.3, R1.4, R1.6, R3.5] Serializa a consulta reconhecida por regras; o JSON desta etapa não é uma saída de LLM.
    def extrair(pergunta):
        return extrair_consulta(pergunta, config, contexto, escopo).model_dump_json()

    return (
        RunnableLambda(str.strip)
        | RunnableLambda(extrair)
        | JsonOutputParser()
        | RunnableLambda(Consulta.model_validate)
    )


# [R1.3, R1.4, R1.6, R3.5] Mesmo contrato com controle imperativo; usado na comparação de planos.
@chain
def preparar_imperativamente(entrada):
    """Mesmo contrato com controle imperativo; usado na comparação de planos."""
    consulta = extrair_consulta(
        entrada['pergunta'].strip(), entrada['config'],
        entrada.get('contexto'), entrada.get('escopo'),
    )
    dados = JsonOutputParser().invoke(consulta.model_dump_json())
    return Consulta.model_validate(dados)


# [R1.3, R1.4, R1.6, R3.5] PromptTemplate produz o JSON consumido pelo agente, com escape correto.
def preparar_requisicao(pergunta, consulta):
    """PromptTemplate produz o JSON consumido pelo agente, com escape correto."""
    template = PromptTemplate.from_template(
        '{{"pergunta": {pergunta}, "consulta": {consulta}}}'
    )
    return template.format(
        pergunta=json.dumps(pergunta, ensure_ascii=False),
        consulta=consulta.model_dump_json(),
    )
