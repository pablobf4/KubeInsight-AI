"""Reconhecimento explícito de investigação em todos os serviços cadastrados."""
import re
from pydantic import Field

from kubeinsight.dominio.contratos import Contrato
from kubeinsight.dominio.consultas import Esclarecimento,reconhecer_servicos,_nome_normalizado
from kubeinsight.dominio.periodos import extrair_periodo


# [R1.2, R3.5, R4.2] Delimita a consulta geral ao cadastro e a um único período de logs.
class ConsultaGeral(Contrato):
    servicos: list[str] = Field(min_length=1)
    inicio_utc: str = ''
    fim_utc: str = ''


# [R1.2, R3.5, R4.2] Reconhece perguntas gerais como "quais pods tiveram erros", sem ampliar pedidos de um serviço específico.
def extrair_consulta_geral(pergunta,config):
    texto=_nome_normalizado(pergunta)
    amplo=re.search(r'\b(?:algum(?:a)?|qualquer|quais|qual|que|todos?(?:\s+os)?|todas?(?:\s+as)?)\s+(?:dos\s+)?(?:pods?|servicos?)\b',texto)
    if not amplo or reconhecer_servicos(pergunta,config.servicos):return None
    if not re.search(r'\b(?:erros?|falhas?|problemas?|investigue|investigar|diagnostico|logs?)\b',texto):return None
    if re.search(r'\bhistoric\w*|\bbase\b|\bfaiss\b',texto):
        raise Esclarecimento('A consulta geral verifica os pods e seus registros disponíveis. Para pesquisar a base histórica, informe um serviço e o ambiente.')
    # Um nome explícito desconhecido não autoriza substituir a pergunta por uma varredura geral.
    if re.search(r'\b(?:pod|servico)\s+(?:chamado|de|do|da)\s+',texto):
        raise Esclarecimento('Não reconheci o serviço informado. Confira o nome ou peça uma verificação de todos os serviços cadastrados.')
    nome_explicito=re.search(r'\b(?:pods?|servicos?)\s+([\w.-]+)',texto)
    if nome_explicito and nome_explicito[1] not in (
        'hoje','agora','atual','atuais','no','na','nos','nas','em','entre','durante',
        'com','tem','estao','esta','estava','estavam','apresenta','apresentam',
        'apresentou','apresentaram','teve','tiveram','registrou','registraram',
        'ocorreu','ocorreram','deu','deram','que','cadastrados','disponiveis'):
        raise Esclarecimento('Não reconheci o serviço informado. Confira o nome ou peça uma verificação de todos os serviços cadastrados.')
    try:periodo=extrair_periodo(pergunta,'America/Sao_Paulo')
    except ValueError as erro:
        raise Esclarecimento('Período inválido. Confira as datas e informe início e fim com DD/MM/AAAA.') from erro
    if not periodo and re.search(r'\b(?:ontem|semana|ultim[oa]s?|recentes?)\b',texto):
        raise Esclarecimento('Informe início e fim com datas para a consulta geral. Sem período, a consulta usa os registros de hoje em Brasília.')
    return ConsultaGeral(servicos=list(config.servicos),
        inicio_utc=periodo[0] if periodo else '',fim_utc=periodo[1] if periodo else '')
