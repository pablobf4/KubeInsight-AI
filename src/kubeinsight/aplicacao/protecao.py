"""Proteção de escopo e reaproveitamento de leituras dentro de um turno."""
import json
from copy import deepcopy
from types import SimpleNamespace
from langchain_core.tools import StructuredTool
from kubeinsight.recuperacao.proveniencia import sanitizar

# [R2.6, R4.2, R5.1] Aplica máscara recursiva aos textos antes de devolver observações ao modelo.
def _sanitizar_dados(valor):
    if isinstance(valor,str):return sanitizar(valor)
    if isinstance(valor,list):return [_sanitizar_dados(v) for v in valor]
    if isinstance(valor,dict):return {k:_sanitizar_dados(v) for k,v in valor.items()}
    return valor

# [R2.6, R4.2, R5.1] Valida escopo e reutiliza leituras concluídas iguais somente neste turno.
def proteger_ferramentas(ferramentas,consulta,observacoes=None,compactar=False):
    """Valida escopo e reutiliza leituras concluídas iguais somente neste turno."""
    mapa={'consultar_pods':'pods','consultar_metricas':'metricas','buscar_erros_historicos':'historico','consultar_investigacoes':'investigacoes','investigar_pods':'diagnostico'}
    resultado=[];leituras={}
    for original in ferramentas:
        # [R2.6, R4.2, R5.1] Confere intenção e recorte, reutiliza apenas leituras completas idênticas e preserva erros observados.
        def chamada(_f=original,**args):
            # [R2.6, R4.2, R5.1] Guarda a observação integral localmente e compacta apenas a projeção enviada ao executor.
            def registrar(retorno,reutilizada=False):
                if observacoes is not None and not reutilizada:
                    observacoes.append((SimpleNamespace(tool=_f.name,tool_input=args),retorno))
                if compactar and _f.name=='investigar_pods' and 'erro' not in retorno:
                    return {k:retorno.get(k) for k in ('servico','contexto','namespace','consultado_em_utc','quantidade','parcial','pods_limitados','janela_logs')} | {
                        'reutilizada_nesta_consulta':reutilizada,
                        'detalhes':'Estados, eventos e logs preservados localmente para exibição. Logs não são enviados ao modelo.'}
                if compactar and _f.name=='buscar_erros_historicos' and 'erro' not in retorno:
                    # O executor só precisa saber o resultado da consulta. Textos
                    # completos/referências ficam no coletor e na síntese tipada.
                    # A projeção é explícita, não um corte oculto da evidência.
                    return {**{k:v for k,v in retorno.items() if k!='evidencias'},
                            'detalhes':'Evidências completas preservadas para catálogo e resposta verificada; omitidas do contexto de orquestração.',
                            'reutilizada_nesta_consulta':reutilizada,
                            'quantidade_evidencias_preservadas':len(retorno.get('evidencias',[]))}
                return {**retorno,'reutilizada_nesta_consulta':True} if reutilizada else retorno
            if mapa[_f.name] not in consulta.intencoes:
                return registrar({'erro':'Ferramenta fora da intenção solicitada.','codigo':'ferramenta_desnecessaria'})
            esperado={'servico':consulta.servico}
            if _f.name=='investigar_pods':
                esperado.update(pod=consulta.pod,inicio_utc=consulta.inicio_utc,fim_utc=consulta.fim_utc)
                # Datas omitidas pelo modelo vêm do recorte já confirmado; datas
                # explícitas divergentes continuam bloqueadas antes da leitura.
                if consulta.inicio_utc or consulta.fim_utc:
                    for campo in ('inicio_utc','fim_utc'):
                        if not args.get(campo):args[campo]=getattr(consulta,campo)
            if _f.name=='buscar_erros_historicos' and not consulta.aplicacao:
                return registrar({'erro':'Aplicação histórica não mapeada para este serviço.','codigo':'recorte_invalido'})
            if _f.name=='consultar_investigacoes':esperado.update(inicio_utc=consulta.inicio_utc,fim_utc=consulta.fim_utc)
            if _f.name=='buscar_erros_historicos':
                esperado=dict(aplicacao=consulta.aplicacao,ambiente=consulta.ambiente,inicio_utc=consulta.inicio_utc,fim_utc=consulta.fim_utc)
            if any(args.get(k,'')!=v for k,v in esperado.items()):
                return registrar({'erro':'Argumentos divergem do recorte confirmado.','codigo':'recorte_invalido'})
            # Defaults omitidos e explícitos identificam a mesma leitura. A chave
            # mantém todos os argumentos; perguntas/filtros diferentes não colidem.
            chave=(_f.name,json.dumps(_f.args_schema.model_validate(args).model_dump(),sort_keys=True,ensure_ascii=False))
            if chave in leituras:return registrar(deepcopy(leituras[chave]),reutilizada=True)
            try:retorno=_sanitizar_dados(_f.invoke(args))
            except Exception as erro:retorno=dict(erro='Falha de ferramenta.',codigo='falha_ferramenta',tipo_erro=type(erro).__name__)
            # Falhas e coletas parciais permitem nova tentativa; resultados completos
            # são preservados antes de devolver uma projeção ao modelo.
            if 'erro' not in retorno and not retorno.get('parcial'):
                leituras[chave]=deepcopy(retorno)
            return registrar(retorno)
        resultado.append(StructuredTool.from_function(chamada,name=original.name,description=original.description,args_schema=original.args_schema))
    return resultado
