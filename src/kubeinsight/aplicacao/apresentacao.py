"""Apresentação para suporte: resumo legível, ocorrências deduplicadas e auditoria separada.

Só reorganiza dados já consultados e o diagnóstico de validação. Não pede nova
geração ao LLM, não infere causa/saúde e não transforma chunks em incidentes.
Mensagens históricas são vinculadas à referência concreta da origem.
"""
import re
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from kubeinsight.dominio.sinais_logs import sinais_do_pod

NOMES_FONTES={'consultar_pods':'Pods no Kubernetes','consultar_metricas':'CPU e memória',
              'buscar_erros_historicos':'Erros históricos','consultar_investigacoes':'Investigações registradas',
              'investigar_pods':'Investigação de pods no Kubernetes'}
MOTIVOS={'nli_indisponivel':'A verificação semântica está indisponível.',
         'timeout':'A consulta excedeu o tempo de espera.',
         'budget_tokens_excedido':'A consulta atingiu o limite de processamento.',
         'sem_evidencia':'Não há evidências suficientes para elaborar a análise.',
         'catalogo_excessivo':'Há contexto demais; restrinja o serviço ou o período.',
         'recusa':'O modelo não forneceu uma análise para esta consulta.',
         'interrompida':'A geração da análise foi interrompida.',
         'formato_invalido':'A análise não passou pela validação de formato.',
         'contexto_excessivo':'Uma evidência ultrapassou o limite de verificação.',
         'fonte_malformada':'Uma fonte retornou dados fora do formato esperado.'}

# [R5.1, R5.5] Exibe segundos em UTC; preserva o valor original na referência de auditoria.
def horario_utc(valor):
    """Exibe segundos em UTC; preserva o valor original na referência de auditoria."""
    if not valor:return 'Horário não informado'
    try:
        data=datetime.fromisoformat(str(valor).replace('Z','+00:00'))
        # O contrato da origem v1 declara UTC para timestamps sem offset.
        data=data.replace(tzinfo=timezone.utc) if data.tzinfo is None else data.astimezone(timezone.utc)
        return data.strftime('%d/%m/%Y %H:%M:%S UTC')
    except (ValueError,TypeError):return 'Horário não reconhecido'

# [R5.1, R5.5] Identifica uma ocorrência pela combinação de aplicação, ambiente, registro e instante.
def _chave_ref(aplicacao,ref):
    return (ref.get('origem','SistemaLog'),aplicacao,ref.get('ambiente'),str(ref.get('registro_id')),ref.get('timestamp_utc'))

# [R5.1, R5.5] Usa o período gravado na coleta; respostas antigas mantêm o rótulo antigo.
def rotulo_janela_logs(obs):
    """Usa o período gravado na coleta; respostas antigas mantêm o rótulo antigo."""
    periodo=obs.get('janela_logs') or {}
    if periodo.get('inicio_local'):
        try:
            data=datetime.fromisoformat(periodo['inicio_local'])
            if periodo.get('fim_local'):
                fim=datetime.fromisoformat(periodo['fim_local'])
                return 'de '+data.strftime('%d/%m/%Y %H:%M:%S')+' a '+fim.strftime('%d/%m/%Y %H:%M:%S')+' (horário de Brasília)'
            return 'desde '+data.strftime('%d/%m/%Y %H:%M')+' (horário de Brasília)'
        except ValueError:pass
    if obs.get('janela_logs_segundos')==3600:return 'da última hora da coleta'
    return 'no período informado pela coleta'

# [R5.1, R5.5] Horários presentes nas linhas, sem presumir cobertura contínua do recorte.
def intervalo_amostra_logs(texto):
    """Horários presentes nas linhas, sem presumir cobertura contínua do recorte."""
    horarios=[]
    for linha in texto.splitlines():
        m=re.match(r'^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d))\s',linha)
        if not m:continue
        try:horarios.append(datetime.fromisoformat(m[1].replace('Z','+00:00')))
        except ValueError:continue
    if not horarios:return None
    # [R5.1, R5.5] Converte um instante da amostra para o horário de Brasília preservando precisão disponível.
    def local(data):
        return data.astimezone(ZoneInfo('America/Sao_Paulo')).strftime('%d/%m/%Y %H:%M:%S.%f')
    return (f'Horários presentes na amostra: {local(min(horarios))} a {local(max(horarios))} '
            '(horário de Brasília). Isso não comprova cobertura contínua do período solicitado.')

# [R5.1, R5.5] Métrica por container, com unidade e horário, preservando valores ausentes.
def resumir_metrica(m):
    """Métrica por container, com unidade e horário, preservando valores ausentes."""
    cpu=f"{m['cpu_milicores']} mCPU" if m.get('cpu_milicores') is not None else 'não informada'
    memoria=f"{m['memoria_mib']} MiB" if m.get('memoria_mib') is not None else 'não informada'
    return (f"CPU: {cpu} · Memória: {memoria}\nColeta: {horario_utc(m.get('coletado_em'))}"
            f" · Janela: {m.get('janela') or 'não informada'}")

# [R5.1, R5.5] Resumo de observações, sem converter prontidão ou silêncio em saúde.
def resumir_diagnostico(obs):
    """Resumo de observações, sem converter prontidão ou silêncio em saúde."""
    pods=obs.get('pods',[])
    if not pods:return 'Nenhum pod foi retornado para o serviço e o nome solicitados neste namespace.'
    prontos=sum(p.get('pod_ready') is True for p in pods)
    running=sum(p.get('fase')=='Running' for p in pods)
    reinicios=[p.get('reinicializacoes') for p in pods]
    partes=[f'{len(pods)} pod(s) retornado(s): {running} em Running e {prontos} com prontidão confirmada.']
    if obs.get('janela_logs',{}).get('tipo')=='intervalo':
        partes.append('Estados e reinicializações refletem a coleta atual, não uma reconstrução dos dias solicitados.')
        if obs['janela_logs'].get('fim_limitado_a_coleta'):
            partes.append('O fim do período dos logs foi limitado ao instante da coleta; o restante do dia ainda não ocorreu.')
    if all(isinstance(n,int) and not isinstance(n,bool) for n in reinicios):
        partes.append(f'Reinicializações registradas: {sum(reinicios)}.')
    else:partes.append('Há contagens de reinicialização não informadas.')
    for etapa,rotulo in [('atual','Estado atual'),('anterior','Estado anterior')]:
        motivos=list(dict.fromkeys((c.get(etapa) or {}).get('motivo') for p in pods for c in p.get('containers',[]) if (c.get(etapa) or {}).get('motivo')))
        if motivos:partes.append(rotulo+' — motivos registrados: '+', '.join(motivos)+'.')
    if obs.get('parcial') or obs.get('erros'):
        partes.append('A coleta foi parcial; consulte as leituras indisponíveis antes de avaliar o resultado.')
    else:
        if all(p.get('eventos_status')=='ok' and not p.get('eventos') for p in pods):
            partes.append('Nenhum evento foi retornado nesta coleta.')
        atuais=[l for p in pods for l in p.get('logs',[]) if not l.get('anterior')]
        if atuais and all(l.get('status')=='vazio' for l in atuais):
            partes.append('Nenhuma linha de stdout/stderr foi retornada '+rotulo_janela_logs(obs)+'.')
        elif atuais and all(l.get('status') in ('vazio','sem_linhas_no_periodo') for l in atuais):
            partes.append('Nenhuma linha com timestamp no intervalo solicitado foi encontrada na amostra retornada; isso não comprova ausência de registros fora da amostra.')
        disponiveis=[l for l in atuais if l.get('status')=='ok' and l.get('texto')]
        if disponiveis:
            linhas=sum(l.get('linhas_amostra',len(l['texto'].splitlines())) for l in disponiveis)
            partes.append(f'Logs atuais disponíveis em {len(disponiveis)} container(s): {linhas} linha(s) nas amostras '+rotulo_janela_logs(obs)+'.')
            intervalo=intervalo_amostra_logs('\n'.join(l['texto'] for l in disponiveis))
            if intervalo:partes.append(intervalo)
    partes.append('Esses dados não confirmam o sucesso das operações do serviço nem uma causa de falha.')
    amostras=[a for p in pods for a in sinais_do_pod(p)]
    varreduras=[l for p in pods for l in p.get('logs',[]) if l.get('varredura')]
    if varreduras:
        partes.append(f"A varredura analisou {sum(l.get('linhas_no_periodo',0) for l in varreduras)} linha(s) no recorte disponível; os trechos exibidos são uma seleção.")
    if amostras:
        atuais=sum(a['linhas_com_marcador'] for a in amostras if not a['anterior'])
        anteriores=sum(a['linhas_com_marcador'] for a in amostras if a['anterior'])
        if atuais or anteriores:
            partes.append(f'Linhas com marcadores explícitos de erro ou exceção nos registros analisados: {atuais} nos logs atuais e {anteriores} nos anteriores. Isso não é contagem de incidentes.')
        elif not obs.get('parcial') and not obs.get('erros'):
            partes.append('Não identifiquei marcadores explícitos de erro nas amostras lidas. Isso não garante ausência de erros; outros formatos e registros fora da amostra não foram avaliados.')
    return ' '.join(partes)

# [R5.1, R5.5] Agrupa a mesma mensagem/HTTP/tipo, mantendo IDs/horários de cada ocorrência.
def _agrupar_historico(observacoes):
    """Agrupa a mesma mensagem/HTTP/tipo, mantendo IDs/horários de cada ocorrência."""
    grupos={}
    for obs in observacoes:
        for e in obs.get('evidencias',[]):
            for ref in e.get('referencias',[]):
                origem=ref.get('campos_origem') or {}
                mensagem=origem.get('mensagem') or e.get('mensagem_erro')
                if not mensagem:continue  # Stack trace genérico não inventa mensagem.
                fragmento=not bool(origem.get('mensagem'))
                tipo=origem.get('tipo_excecao') or e.get('tipo_excecao')
                nivel=origem.get('nivel',ref.get('nivel'))
                http=origem.get('status_http')
                chave=(e.get('aplicacao'),ref.get('ambiente'),mensagem,tipo,nivel,http,fragmento)
                if chave not in grupos:
                    grupos[chave]=dict(mensagem=mensagem,aplicacao=e.get('aplicacao'),ambiente=ref.get('ambiente'),
                        tipo_excecao=tipo,nivel=nivel,status_http=http,fragmento=fragmento,ocorrencias={})
                ocorrencias=grupos[chave]['ocorrencias'];kr=_chave_ref(e.get('aplicacao'),ref)
                if kr not in ocorrencias:
                    ocorrencias[kr]=dict(registro_id=ref.get('registro_id'),timestamp_utc=ref.get('timestamp_utc'),
                        horario=horario_utc(ref.get('timestamp_utc')),ambiente=ref.get('ambiente'),
                        aplicacao=e.get('aplicacao'),origem=ref.get('origem','SistemaLog'),
                        origem_sha256=ref.get('origem_sha256'),detalhes_origem=ref.get('detalhes_origem') or {},chunks=[],conteudos=[])
                item=ocorrencias[kr]
                if not item['detalhes_origem'] and ref.get('detalhes_origem'):item['detalhes_origem']=ref['detalhes_origem']
                if ref.get('chunk_id') and ref['chunk_id'] not in item['chunks']:item['chunks'].append(ref['chunk_id'])
                if e.get('conteudo_id') and e['conteudo_id'] not in item['conteudos']:item['conteudos'].append(e['conteudo_id'])
    saida=[]
    for g in grupos.values():
        g['ocorrencias']=sorted(g['ocorrencias'].values(),key=lambda r:(str(r['timestamp_utc'] or ''),str(r['registro_id'])),reverse=True)
        saida.append(g)
    # HTTP 5xx aparece primeiro como histórico, sem atribuir gravidade ao estado atual.
    return sorted(saida,key=lambda g:(not (isinstance(g['status_http'],int) and g['status_http']>=500),g['mensagem']))

# [R5.1, R5.5] Monta contrato de exibição a partir de observações; dados não viram interpretação.
def construir_visao(resultado,validacao,*,modo='real',escopo=None,status=None):
    """Monta contrato de exibição a partir de observações; dados não viram interpretação.

    Estado consultado diretamente continua visível quando NLI falha, com aviso
    explícito. O rascunho livre do agente nunca é lido por este módulo.
    """
    por_fonte={};erros=[];fontes=[];tentativas_corrigidas=[]
    etapas=resultado.get('intermediate_steps',[])
    for posicao,(acao,obs) in enumerate(etapas):
        nome=acao.tool
        if nome not in fontes:fontes.append(nome)
        if not isinstance(obs,dict) or 'erro' in obs:
            # [R2.6, R5.1, R5.5] Uma chamada barrada antes da leitura não é uma
            # pendência quando o agente corrige o recorte e conclui a mesma
            # ferramenta depois. A trajetória e a auditoria conservam a recusa.
            corrigida=isinstance(obs,dict) and obs.get('codigo')=='recorte_invalido' and any(
                posterior.tool==nome and isinstance(dados,dict) and 'erro' not in dados
                and not dados.get('parcial') and not dados.get('erros')
                for posterior,dados in etapas[posicao+1:])
            if corrigida:
                tentativas_corrigidas.append(dict(ferramenta=nome,tentativa=posicao+1,codigo=obs['codigo']))
                continue
            erros.append(dict(fonte=NOMES_FONTES.get(nome,nome),mensagem=obs.get('erro','Retorno não reconhecido.') if isinstance(obs,dict) else 'Retorno não reconhecido.'))
        else:por_fonte.setdefault(nome,[]).append(obs)
    pods=[];metricas=[];consultas=[]
    for obs in por_fonte.get('consultar_pods',[]):
        consultas.append({k:obs.get(k) for k in ('contexto','namespace','consultado_em_utc')})
        for p in obs.get('pods',[]):pods.append(dict(p))
    diagnosticos=por_fonte.get('investigar_pods',[])
    for obs in diagnosticos:
        consultas.append({k:obs.get(k) for k in ('contexto','namespace','consultado_em_utc')})
        for p in obs.get('pods',[]):
            if not any(p.get('pod')==atual.get('pod') for atual in pods):pods.append(dict(p))
        for e in obs.get('erros',[]):
            erros.append(dict(fonte=' · '.join(str(x) for x in (e.get('fonte'),e.get('pod'),e.get('container')) if x),
                mensagem=e.get('mensagem','Leitura não disponível.')+(f" (HTTP {e['status_http']})" if e.get('status_http') else '')))
    for obs in por_fonte.get('consultar_metricas',[]):
        consultas.append({k:obs.get(k) for k in ('contexto','namespace','consultado_em_utc')})
        for p in obs.get('pods',[]):
            for c in p.get('containers',[]):metricas.append(dict(pod=p.get('pod'),coletado_em=p.get('coletado_em'),janela=p.get('janela'),
                amostra_antiga=p.get('amostra_antiga'),idade_segundos=p.get('idade_segundos'),**c))
    historico=por_fonte.get('buscar_erros_historicos',[])
    grupos=_agrupar_historico(historico)
    investigacoes=[r for o in por_fonte.get('consultar_investigacoes',[]) for r in o.get('investigacoes',[])]
    limites=[]
    if 'consultar_pods' in por_fonte or diagnosticos:limites.append('Prontidão do pod não comprova o funcionamento completo da aplicação nem o sucesso das operações do serviço.')
    for obs in diagnosticos:
        limites.extend(l for l in obs.get('limitacoes',[]) if l not in limites)
        if obs.get('pods_limitados') or any(p.get('containers_limitados') or p.get('eventos_limitados') for p in obs.get('pods',[])):
            limites.append('A coleta atingiu um limite de pods, containers ou eventos. Refine a investigação pelo nome exato do pod.')
    if historico:limites.append('Os registros abaixo são históricos; não confirmam que a falha esteja acontecendo agora.')
    if any(o.get('contexto_limitado') or o.get('referencias_limitadas') for o in historico):
        limites.append('A busca retornou uma amostra limitada de trechos e referências, não todos os registros da base.')
    if 'consultar_investigacoes' in por_fonte and not investigacoes:
        limites.append('Nenhuma investigação retornada neste banco e recorte; isso não significa ausência de erros.')
    for o in por_fonte.get('consultar_investigacoes',[]):
        if o.get('registros_sem_origem'):limites.append('Registros sem origem classificada foram omitidos do resultado.')
        if o.get('limite_escopo') and o['limite_escopo'] not in limites:limites.append(o['limite_escopo'])
    if any(m.get('amostra_antiga') for m in metricas):limites.append('Há amostras de métricas antigas; confira o horário de coleta.')
    aprovadas=validacao.get('afirmacoes_com_suporte_estimado',[])
    bloqueadas=validacao.get('afirmacoes_bloqueadas',[])
    motivos=[MOTIVOS.get(a.get('motivo'),'A afirmação não recebeu suporte suficiente e foi omitida.') for a in bloqueadas]
    erro=validacao.get('erro')
    estado=status or validacao.get('status','inconclusiva')
    if erro:mensagem=MOTIVOS.get(erro,'A análise automática não foi concluída.')+' Os dados consultados diretamente continuam disponíveis.'
    elif estado=='parcial':mensagem='Uma parte da consulta não foi concluída. Veja as fontes indisponíveis e os dados obtidos.'
    elif not aprovadas:mensagem='Nenhuma interpretação recebeu suporte suficiente. Veja os dados consultados e as limitações.'
    else:mensagem='A análise passou pelos controles de referência e suporte semântico, com os limites descritos abaixo.'
    return dict(versao='usuario-v1',modo=modo,run_id=resultado.get('run_id'),escopo=escopo or {},
        fontes=fontes,consultas=consultas,pods=pods,metricas=metricas,historico=grupos,
        pods_consultados='consultar_pods' in por_fonte or bool(diagnosticos),metricas_consultadas='consultar_metricas' in por_fonte,
        diagnosticos=diagnosticos,
        historico_consultado=bool(historico),investigacoes_consultadas='consultar_investigacoes' in por_fonte,
        investigacoes=investigacoes,erros=erros,tentativas_corrigidas=tentativas_corrigidas,limitacoes=limites,
        verificacao=dict(status=estado,mensagem=mensagem,aprovadas=len(aprovadas),bloqueadas=len(bloqueadas),
            motivos_bloqueio=list(dict.fromkeys(motivos)),detalhes=validacao.get('verificacao',{})),
        hipoteses=list(dict.fromkeys(x['texto'] for x in validacao.get('hipoteses_nao_validadas',[]) if x.get('texto','').strip())),
        sugestoes=list(dict.fromkeys(x['texto'] for x in validacao.get('sugestoes_gerais_nao_validadas',[]) if x.get('texto','').strip())))

# [R5.1, R5.5] Escapa marcadores de apresentação para preservar o texto original na saída resumida.
def _md(valor):
    return re.sub(r'([\\`*_{}\[\]<>|#!])',r'\\\1',str(valor))

# [R5.1, R5.5] Resumo para CLI/API, sem JSON, hashes ou blocos vazios de hipóteses.
def resumo_textual(visao):
    """Resumo para CLI/API, sem JSON, hashes ou blocos vazios de hipóteses."""
    s=visao['escopo'];linhas=['DEMONSTRAÇÃO DUMMY — dados fictícios' if visao['modo']=='demo' else 'CONSULTAS REAIS — leitura',
        f"Consulta: {_md(s.get('servico','serviço'))}"+(f" · histórico em {_md(s['ambiente'])}" if visao['historico_consultado'] and s.get('ambiente') else '')]
    if visao['pods_consultados']:
        ps=visao['pods'];prontos=sum(p.get('pod_ready') is True for p in ps)
        linhas+=['','Estado observado dos pods',f'{len(ps)} pod(s) retornado(s); {prontos} com prontidão confirmada nesta consulta.']
        for p in ps:
            ready='pronto' if p.get('pod_ready') is True else 'não pronto' if p.get('pod_ready') is False else 'prontidão não informada'
            reinicios=p.get('reinicializacoes')
            linhas.append(f"- {_md(p.get('pod','Pod sem nome'))}: fase {_md(p.get('fase') or 'não informada')}, {ready}; reinicializações: {reinicios if reinicios is not None else 'não informadas'}.")
    if visao['metricas_consultadas']:
        linhas+=['','CPU e memória observadas']
        if not visao['metricas']:linhas.append('Nenhuma amostra retornada neste recorte.')
        for m in visao['metricas']:
            linhas.append(f"- {_md(m.get('pod'))} / {_md(m.get('nome'))}: "+_md(resumir_metrica(m)))
    for obs in visao.get('diagnosticos',[]):
        linhas+=['','Investigação do Kubernetes · logs '+rotulo_janela_logs(obs)]
        linhas.append(resumir_diagnostico(obs))
        for p in obs.get('pods',[]):
            linhas.append('Pod: '+_md(p['pod']))
            for c in p.get('containers',[]):
                for etapa in ('atual','anterior'):
                    e=c.get(etapa)
                    if e:linhas.append(f"- Container {_md(c['nome'])}, estado {etapa}: {_md(e.get('estado'))}; motivo: {_md(e.get('motivo') or 'não informado')}; código de saída: {_md(e.get('codigo_saida'))}.")
            for e in p.get('eventos',[]):
                linhas.append(f"- Evento {_md(e.get('tipo'))}: {_md(e.get('motivo'))} · {_md(e.get('mensagem'))} · {horario_utc(e.get('ultimo_em_utc'))}.")
            if not p.get('eventos'):
                linhas.append('Eventos: nenhum retornado nesta coleta.' if p.get('eventos_status')=='ok' else 'Eventos: leitura não concluída.')
            for log in p.get('logs',[]):
                linhas.append(f"- Logs {'anteriores' if log['anterior'] else 'atuais'} de {_md(log['container'])}: {_md(log['status'])}."+(' Amostra disponível na interface e na auditoria.' if log.get('texto') else ''))
    if visao['historico_consultado']:
        linhas+=['','Mensagens históricas recuperadas']
        if not visao['historico']:linhas.append('Nenhuma mensagem explícita disponível nos trechos recuperados.')
        for g in visao['historico']:
            http=f"HTTP {g['status_http']}" if g.get('status_http') is not None else 'HTTP não informado'
            linhas.append(f"- {_md(g['mensagem'])} ({http}; {_md(g.get('nivel') or 'nível não informado')})"+(' [fragmento]' if g['fragmento'] else ''))
            for ref in g['ocorrencias']:linhas.append(f"  Registro {_md(ref['registro_id'])} · {ref['horario']} · {_md(ref['ambiente'])}.")
    if visao['investigacoes_consultadas']:
        linhas+=['',f"Investigações registradas: {len(visao['investigacoes'])} retornada(s) neste banco e recorte."]
        for r in visao['investigacoes']:linhas.append(f"- Registro {_md(r.get('id'))}: {_md(r.get('sintoma','Sintoma não informado'))}.")
        if not visao['investigacoes'] and not visao['pods_consultados']:
            linhas.append(f"Para verificar se o serviço está em execução, pergunte: “{_md(s.get('servico','O serviço'))} está ativo?”.")
    if visao['erros']:
        linhas+=['','Fontes indisponíveis']+[f"- {e['fonte']}: {_md(e['mensagem'])}" for e in visao['erros']]
    linhas+=['','Verificação da análise: '+visao['verificacao']['mensagem']]
    if visao['limitacoes']:linhas+=['','Limites da consulta']+['- '+l for l in visao['limitacoes']]
    for campo,titulo in [('hipoteses','Hipóteses não confirmadas'),('sugestoes','Próximas verificações sugeridas')]:
        if visao[campo]:linhas+=['',titulo]+['- '+_md(x) for x in visao[campo]]
    return '\n'.join(linhas)
