"""Datas explícitas da pergunta, com fuso definido e sem ignorar formatos locais."""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


# [R3.5, R4.2, R4.3] Interpreta datas brasileiras/ISO e devolve limites inclusivos normalizados em UTC.
def extrair_periodo(pergunta, fuso='UTC'):
    padrao = r'(?<![\w-])(?:\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?|\d{2}[-/]\d{2}[-/]\d{4})(?![\w-])'
    datas = re.findall(padrao, pergunta)
    if not datas:
        return None
    if len(datas) > 2:
        raise ValueError('Informe somente a data inicial e a final.')
    valores = []
    for texto in datas:
        if re.fullmatch(r'\d{2}[-/]\d{2}[-/]\d{4}', texto):
            data = datetime.strptime(texto.replace('/', '-'), '%d-%m-%Y')
        else:
            data = datetime.fromisoformat(texto.replace('Z', '+00:00'))
        if data.tzinfo is None:
            data = data.replace(tzinfo=ZoneInfo(fuso))
        valores.append(data)
    inicio, fim = valores[0], valores[-1]
    if 'T' not in datas[-1]:
        fim += timedelta(days=1) - timedelta(microseconds=1)
    if inicio > fim:
        raise ValueError('A data inicial deve ser anterior à final.')
    return inicio.astimezone(timezone.utc).isoformat(), fim.astimezone(timezone.utc).isoformat()
