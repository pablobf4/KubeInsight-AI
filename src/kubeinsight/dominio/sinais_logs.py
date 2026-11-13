"""Identifica marcadores explícitos em amostras; não infere incidentes ou causas.

Preserva a linha literal e sua posição. Um resultado vazio não certifica
ausência de erros: formatos não reconhecidos e linhas fora da amostra escapam.
"""
import json
import re

_TIMESTAMP=re.compile(r'^\s*\[?\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)?\]?\s+')
_ANSI=re.compile(r'\x1b\[[0-9;]*m')
_NIVEL=re.compile(r'^(?:\[(?:\d\d:\d\d:\d\d(?:\.\d+)?\s+)?(ERROR|ERR|FATAL|FTL|CRITICAL|CRIT)\]|(ERROR|ERR|FATAL|CRITICAL|FAIL)(?=[:\s\[]))',re.I)

# [R4.2, R5.1] Retorna linhas com nível explícito ou exceção declarada, sem contar incidentes.
def identificar_sinais(texto,limite=20):
    """Retorna linhas com nível explícito ou exceção declarada, sem contar incidentes."""
    sinais=[];total=0
    for numero,literal in enumerate(texto.splitlines(),1):
        linha=_ANSI.sub('',literal).strip()
        for _ in range(2):linha=_TIMESTAMP.sub('',linha,count=1).lstrip()
        marcador=None
        if linha.startswith('{'):
            try:
                dado=json.loads(linha)
                if isinstance(dado,dict):
                    nivel=next((dado[k] for k in ('level','Level','LogLevel','severity','Severity','@l') if k in dado),None)
                    if isinstance(nivel,str) and nivel.casefold() in ('error','err','fatal','critical'):
                        marcador='nível '+nivel
            except (ValueError,TypeError):pass
        else:
            m=_NIVEL.match(linha)
            if m:marcador='nível '+(m[1] or m[2])
            elif re.match(r'^Unhandled exception\b',linha,re.I):marcador='exceção não tratada declarada'
            elif re.match(r'^(?:[\w`]+\.)*[\w`]*Exception\s*:',linha):marcador='exceção declarada'
        if marcador:
            total+=1
            if len(sinais)<limite:sinais.append(dict(linha=numero,marcador=marcador,texto=literal))
    return dict(sinais=sinais,linhas_com_marcador=total,limitado=total>len(sinais))

# [R4.2, R5.1] Aplica somente a amostras lidas, mantendo container e instância de origem.
def sinais_do_pod(pod):
    """Aplica somente a amostras lidas, mantendo container e instância de origem."""
    saida=[]
    for log in pod.get('logs',[]):
        if log.get('status')=='ok' and (log.get('texto') or log.get('analise_sinais')):
            analise=log.get('analise_sinais') or identificar_sinais(log['texto'])
            saida.append(dict(container=log['container'],anterior=log.get('anterior',False),
                origem_linhas='leitura' if log.get('analise_sinais') else 'amostra',**analise))
    return saida
