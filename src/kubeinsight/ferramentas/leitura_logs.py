"""Varredura local limitada: analisa o fluxo e guarda apenas evidências e contexto.

Não usa tail para decidir se houve erro no dia. Os limites de leitura e os de
exibição são separados; atingir um limite torna a cobertura explicitamente parcial.
"""
import codecs
import re
import time
from collections import deque
from datetime import datetime

from urllib3.exceptions import HTTPError

from kubeinsight.dominio.sinais_logs import identificar_sinais
from kubeinsight.recuperacao.proveniencia import sanitizar

BYTES_VARREDURA_LOG=64*1024*1024
BYTES_VARREDURA_TOTAL=128*1024*1024
BYTES_LINHA=65536
_DATA=re.compile(r'^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d))\s')


# [R2.4, R4.2, R5.1] Consome o fluxo sem follow e preserva sinais anteriores às últimas linhas de atividade.
def ler_logs(resposta,periodo,*,limite_bytes,prazo,linhas_amostra,bytes_amostra):
    """Lê até EOF ou limite; mantém contexto de erros e uma amostra recente.

    A resposta HTTP é fechada mesmo se a leitura falhar. Textos já materializados
    também são aceitos para fontes locais e testes sem acesso ao Kubernetes.
    """
    recentes=deque(maxlen=linhas_amostra)
    antes=deque(maxlen=3)
    contexto={}
    sinais=[]
    total_sinais=0
    lidas=0
    no_periodo=0
    fora=0
    sem_timestamp=0
    primeiro=ultimo=None
    apos=0
    recebidos=0
    motivo=None
    erro_leitura=None
    linhas_truncadas=0
    inicio=datetime.fromisoformat(periodo['inicio_utc'])
    fim=datetime.fromisoformat(periodo['fim_utc']) if periodo.get('fim_utc') else None

    # [R4.2, R5.1] Aplica o recorte antes de classificar e numera evidências na leitura original.
    def analisar(linha):
        nonlocal lidas,no_periodo,fora,sem_timestamp,primeiro,ultimo,apos,total_sinais
        lidas+=1
        m=_DATA.match(linha)
        try:data=datetime.fromisoformat(m[1].replace('Z','+00:00')) if m else None
        except ValueError:data=None
        if data is None and periodo['tipo']=='intervalo':
            sem_timestamp+=1
            return
        if data is not None and (data<inicio or (fim and data>fim)):
            fora+=1
            return
        no_periodo+=1
        if data:
            primeiro=data if primeiro is None else min(primeiro,data)
            ultimo=data if ultimo is None else max(ultimo,data)
        original=identificar_sinais(linha,limite=1)
        texto=linha[:min(BYTES_LINHA,bytes_amostra)]
        item=(lidas,texto)
        recentes.append(item)
        if original['linhas_com_marcador']:
            total_sinais+=1
            if len(sinais)<20:
                sinal=original['sinais'][0]
                sinais.append(dict(linha=lidas,marcador=sinal['marcador'],texto=sanitizar(texto),
                    texto_truncado=len(linha)>len(texto)))
                contexto.update(antes)
                contexto[lidas]=texto
                apos=10
        elif apos:
            contexto[lidas]=texto
            apos-=1
        antes.append(item)

    # [R2.4, R4.2] Divide fontes locais em blocos como a resposta HTTP, respeitando o limite sem carregar tudo novamente.
    def blocos():
        if isinstance(resposta,(str,bytes)):
            valor=resposta.encode('utf-8') if isinstance(resposta,str) else resposta
            for pos in range(0,len(valor),65536):yield valor[pos:pos+65536]
        else:
            yield from resposta.stream(amt=65536,decode_content=True)

    decoder=codecs.getincrementaldecoder('utf-8')(errors='replace')
    pendente=''
    descartar=False
    try:
        for bloco in blocos():
            if time.monotonic()>=prazo:
                motivo='tempo'
                break
            restante=limite_bytes-recebidos
            if len(bloco)>restante:
                bloco=bloco[:restante]
                motivo='bytes'
            recebidos+=len(bloco)
            partes=(pendente+decoder.decode(bloco)).split('\n')
            pendente=partes.pop()
            for linha in partes:
                if descartar:
                    descartar=False
                    continue
                if len(linha)>BYTES_LINHA:
                    linha=linha[:BYTES_LINHA]+' [LINHA TRUNCADA]'
                    linhas_truncadas+=1
                analisar(linha.rstrip('\r'))
            if len(pendente)>BYTES_LINHA:
                if not descartar:
                    analisar(pendente[:BYTES_LINHA]+' [LINHA TRUNCADA]')
                    linhas_truncadas+=1
                pendente=''
                descartar=True
            if motivo or recebidos>=limite_bytes:
                motivo=motivo or 'bytes'
                break
        if pendente and not descartar and not motivo:
            analisar((pendente+decoder.decode(b'',final=True)).rstrip('\r'))
    except (HTTPError,OSError,TimeoutError) as erro:
        erro_leitura=type(erro).__name__
        motivo='falha_leitura'
    finally:
        if not isinstance(resposta,(str,bytes)):
            resposta.close()
            resposta.release_conn()
    escolhidas=sorted(contexto.items()) if sinais else list(recentes)
    linhas=[]
    tamanho=0
    for _,texto in escolhidas[:linhas_amostra]:
        texto=sanitizar(texto)
        tamanho+=len(texto.encode('utf-8'))+1
        if tamanho>bytes_amostra:break
        linhas.append(texto)
    return dict(texto='\n'.join(linhas),linhas_amostra=len(linhas),
        linhas_recebidas=lidas,linhas_no_periodo=no_periodo,linhas_sem_timestamp=sem_timestamp,
        linhas_fora_periodo=fora,linhas_limitadas=no_periodo>len(linhas),
        analise_sinais=dict(sinais=sinais,linhas_com_marcador=total_sinais,limitado=total_sinais>len(sinais)),
        varredura=dict(bytes_lidos=recebidos,concluida=motivo is None and not linhas_truncadas,
            motivo_limite=motivo or ('linha_extensa' if linhas_truncadas else None),tipo_erro=erro_leitura,
            linhas_truncadas=linhas_truncadas,
            primeiro_registro_utc=primeiro.isoformat() if primeiro else None,
            ultimo_registro_utc=ultimo.isoformat() if ultimo else None))
