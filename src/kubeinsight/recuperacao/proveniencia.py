"""Catálogo por ocorrência a partir de logs locais; nunca grava os logs no console.

Os hashes auditam o original; o texto entregue às ferramentas passa por máscara.
Regex reduz exposição comum, mas não garante anonimização de conteúdo arbitrário.
"""
import hashlib
import json
import re
from pathlib import Path

# [R4.5, R5.1] Mascara credenciais e emails comuns antes de qualquer chamada externa.
def sanitizar(texto: str) -> str:
    """Mascara credenciais e emails comuns antes de qualquer chamada externa."""
    texto = re.sub(r'\beyJ[\w-]+\.[\w-]+\.[\w-]+\b','[JWT_REMOVIDO]',texto)
    texto = re.sub(r'(?i)Bearer\s+[^\s,;]+','Bearer [REMOVIDO]',texto)
    texto = re.sub(r'(?i)((?:api[_-]?key|password|senha|token|secret)\s*[=:]\s*)[^\s,;]+',r'\1[REMOVIDO]',texto)
    texto = re.sub(r'''(?i)(["'](?:api[_-]?key|password|senha|token|secret)["']\s*:\s*)(["'])(.*?)(\2)''',r'\1"[REMOVIDO]"',texto)
    return re.sub(r'\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b','[EMAIL_REMOVIDO]',texto)

# [R4.5, R5.1] Inclui aplicação, ambiente, ID e horário; origem é fixada pelo catálogo.
def chave_ocorrencia(aplicacao, ambiente, registro_id, timestamp):
    """Inclui aplicação, ambiente, ID e horário; origem é fixada pelo catálogo."""
    return (str(aplicacao),str(ambiente),str(registro_id),str(timestamp))

# [R4.5, R5.1] Projeção local de campos técnicos, com máscara e limites explícitos.
def extrair_detalhes_origem(registro):
    """Projeção local de campos técnicos, com máscara e limites explícitos.

    Não inclui usuário, IP ou PropertiesJson. Não modifica o registro original.
    Exceção interna, quando armazenada, permanece no texto da exceção completa.
    """
    mapa={'Exception':('excecao',12000),'StackTrace':('stack_trace',20000),
        'RequestPath':('caminho_requisicao',2000),'HttpMethod':('metodo_http',32),
        'Source':('componente',1000),'Subsystem':('subsistema',1000),
        'CorrelationId':('correlation_id',256),'TraceId':('trace_id',256),'SpanId':('span_id',256),
        'MachineName':('maquina',256),'ProcessName':('processo',256)}
    detalhes={};limitados=[]
    for original,(campo,limite) in mapa.items():
        valor=registro.get(original)
        if valor is None or not str(valor).strip():continue
        texto=sanitizar(str(valor))
        detalhes[campo]=texto[:limite]
        if len(texto)>limite:limitados.append(campo)
    if limitados:detalhes['campos_limitados']=limitados
    return detalhes

# [R4.5, R5.1] Lê arquivo de origem sem efeitos externos; rejeita duplicatas conflitantes.
def carregar_catalogo(caminho: str | Path) -> dict:
    """Lê arquivo de origem sem efeitos externos; rejeita duplicatas conflitantes."""
    caminho = Path(caminho)
    registros = json.loads(caminho.read_text(encoding='utf-8-sig'))
    catalogo = {}
    for r in registros:
        chave = chave_ocorrencia(r['Application'],r['Environment'],r['Id'],r['TimestampUtc'])
        sha = hashlib.sha256(json.dumps(r,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        tipo = re.match(r'^([\w.]+(?:Exception|Error))\b',r.get('Exception') or '')
        valor = dict(origem='SistemaLog',origem_sha256=sha,detalhes_origem=extrair_detalhes_origem(r),campos_origem=dict(
            mensagem=sanitizar(r.get('Message') or ''),nivel=r.get('Level'),
            status_http=r.get('StatusCode'),tipo_excecao=tipo.group(1) if tipo else None))
        if chave in catalogo and catalogo[chave]!=valor: raise ValueError('Ocorrência duplicada conflitante na origem.')
        catalogo[chave] = valor
    return catalogo

# [R4.5, R5.1] Vincula cada referência ao original exato; ausências não são preenchidas.
def enriquecer_referencias(retorno: dict, catalogo: dict) -> dict:
    """Vincula cada referência ao original exato; ausências não são preenchidas."""
    encontrados = 0
    for e in retorno.get('evidencias',[]):
        for ref in e['referencias']:
            chave = chave_ocorrencia(e['aplicacao'],ref.get('ambiente'),ref['registro_id'],ref.get('timestamp_utc'))
            if chave in catalogo:
                ref.update(catalogo[chave]); encontrados += 1
    retorno['referencias_com_catalogo_origem'] = encontrados
    retorno['catalogo_versao'] = 'ocorrencias-v1'
    return retorno
