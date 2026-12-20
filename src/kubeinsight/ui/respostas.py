"""Renderização Streamlit: resposta legível e evidências detalhadas sob demanda.

Não consulta APIs nem altera decisões da verificação. Textos de logs são
exibidos como texto, sem interpretar Markdown ou instruções dentro da fonte.
"""
from kubeinsight.aplicacao.apresentacao import horario_utc,NOMES_FONTES,rotulo_janela_logs,intervalo_amostra_logs,resumir_metrica
from kubeinsight.dominio.sinais_logs import sinais_do_pod
from kubeinsight.aplicacao.resumo_usuario import construir_resumo_usuario,mensagem_amigavel,resumo_para_texto


# [R5.1, R5.5] Mostra primeiro um resumo acessível; os dados originais e a auditoria ficam disponíveis sob demanda.
def renderizar_resposta(resultado,chave):
    import streamlit as st
    if resultado.get('tipo_consulta')=='geral':
        from kubeinsight.ui.consulta_geral import renderizar_consulta_geral
        renderizar_consulta_geral(resultado,chave)
        return
    if not resultado.get('visao'):
        st.info(mensagem_amigavel(resultado))
        return
    resumo=construir_resumo_usuario(resultado)
    st.subheader(resumo['servico'])
    if resumo['modo']=='demo':
        st.caption('Exemplo com dados fictícios')
    if resultado.get('coordenacao'):
        parecer = resultado['coordenacao']
        st.caption('Supervisor → ' + ' → '.join(e['agente'] for e in parecer['eventos']) + ' → supervisor')
        st.info(parecer['conclusao'])
        consenso = parecer.get('consenso_memoria')
        if consenso and any(v['favoravel'] for v in consenso['votos'].values()):
            with st.expander('Como a hipótese de memória foi avaliada'):
                st.write(f"Apoio ponderado à priorização da hipótese: {consenso['apoio']:.0%}. "
                         "O limiar é 60%. O percentual não mede a probabilidade da causa.")
                for agente, voto in consenso['votos'].items():
                    rotulo = 'Diagnóstico' if agente == 'diagnostico' else 'Auditor temporal'
                    decisao = 'priorizar' if voto['favoravel'] else 'não priorizar'
                    st.write(f"{rotulo} · peso {voto['peso']} · {decisao}")
        if parecer.get('fidelidade', {}).get('decisao') == 'parcial':
            st.warning('A auditoria identificou uma parte do pedido sem cobertura completa.')
        with st.expander('Delegações e revisão das evidências'):
            st.json(parecer)
    if resumo['incompleto']:
        st.warning('Algumas informações não puderam ser consultadas. Este resultado está incompleto.')
        for texto in resumo['pendencias'][:3]:
            st.write(texto)
    if resumo['achados'] or any(i['falha'] for i in resumo['historico_resumido']) or 'atenção' in resumo['situacao'] or 'Não consegui' in resumo['situacao']:
        st.warning(resumo['situacao'])
    else:
        st.info(resumo['situacao'])
    if resumo['estado_servico'] and resumo['estado_servico'] != resumo['situacao']:
        st.write('Estado do serviço: '+resumo['estado_servico']+'.')
    if resumo['horario']:
        st.caption('Estado consultado em '+resumo['horario']+' · horário de Brasília')
    for texto in resumo['observacoes']:
        st.write(texto)
    if resumo['periodo']:
        st.caption(resumo['periodo']+' · horário de Brasília')
    if resumo['achados']:
        st.markdown('**O que apareceu nos registros**')
        for achado in resumo['achados']:
            st.write(achado['descricao'])
            st.caption(f"{achado['linhas']} linha(s) na lista resumida"+(' · '+achado['horario'] if achado['horario'] else ''))
        st.caption('O mesmo problema pode aparecer em várias linhas. Essa quantidade não representa o total de incidentes.')
    if resumo['metricas']:
        st.markdown('**Uso de recursos no momento da medição**')
        for m in resumo['metricas']:
            cols=st.columns(2)
            cols[0].metric('Processador utilizado',m['cpu'],help='Quantidade usada na amostra, sem indicar porcentagem de capacidade. “< 0,01” significa menos de 0,01 núcleo e não consumo zero.')
            cols[1].metric('Memória utilizada',m['memoria'],help='Valor apresentado em megabytes, convertido da unidade original.')
            st.caption('Medição em '+m['horario']+(' · Esta medição pode estar desatualizada.' if m['antiga'] else ''))
    if resumo['historico_resumido']:
        st.markdown('**Mensagens encontradas em registros anteriores**')
        for item in resumo['historico_resumido'][:3]:
            st.caption(item['categoria'])
            st.text(item['descricao'])
            if item['horario']:
                st.caption('Exemplo registrado em '+item['horario'])
            if item['detalhe_exemplo']:
                st.write(item['detalhe_exemplo'])
            if item['descricao'] != item['mensagem_original']:
                with st.expander('Ver mensagem original'):
                    st.text(item['mensagem_original'])
        if len(resumo['historico_resumido'])>3:
            st.caption('Há outras mensagens nos detalhes desta consulta.')
    if resumo['registros']:
        st.markdown('**Investigações já registradas**')
        for item in resumo['registros'][:3]:
            st.text(item.get('sintoma') or 'Registro sem descrição do sintoma.')
    if resumo['avisos']:
        with st.expander('Como interpretar este resultado'):
            for aviso in resumo['avisos']:
                st.write(aviso)
    st.download_button('Salvar este resultado',resumo_para_texto(resumo),
        file_name='resultado-consulta.txt',mime='text/plain',key='resumo-usuario-'+chave)
    if st.toggle('Ver registros completos e detalhes da consulta',value=False,key='detalhes-usuario-'+chave):
        renderizar_detalhes(resultado,chave)

# [R5.1, R5.5] Preserva a visualização completa das fontes e da auditoria, acessada após escolha explícita do usuário.
def renderizar_detalhes(resultado,chave):
    """Mostra resumo, dados, registros e limitações; diagnóstico fica recolhido."""
    import streamlit as st
    v=resultado.get('visao')
    if not v:
        st.info(resultado['resposta']);return
    estado=v['verificacao'];escopo=v['escopo']
    st.subheader('Dados originais da consulta')
    st.caption('Serviço: '+escopo.get('servico','não informado')+'. Estes dados permitem conferir o resumo e investigar as fontes.')
    st.caption(('Demonstração DUMMY' if v['modo']=='demo' else 'Consulta real')+
        (' · Histórico em '+escopo['ambiente'] if v['historico_consultado'] and escopo.get('ambiente') else
         ' · Investigações por serviço' if v['investigacoes_consultadas'] and not v['pods_consultados'] and not v['metricas_consultadas'] else ''))
    if estado['status']!='validada':st.warning(estado['mensagem'])
    if v['pods_consultados']:
        st.markdown('**Estado observado dos pods**')
        ps=v['pods'];cols=st.columns(3)
        cols[0].metric('Pods retornados',len(ps))
        cols[1].metric('Com prontidão confirmada',f"{sum(p.get('pod_ready') is True for p in ps)}/{len(ps)}")
        reinicios=[p.get('reinicializacoes') for p in ps]
        cols[2].metric('Reinicializações observadas',sum(reinicios) if ps and all(isinstance(n,int) for n in reinicios) else 'Não informado')
        if ps:
            if v.get('diagnosticos'):
                for p in ps:
                    pronto='Pronto' if p.get('pod_ready') is True else 'Não pronto' if p.get('pod_ready') is False else 'Prontidão não informada'
                    containers=f"{p['containers_prontos']}/{p['total_containers']}" if p.get('containers_prontos') is not None and p.get('total_containers') is not None else 'não informado'
                    st.text(f"{p.get('pod')}\nFase: {p.get('fase') or 'Não informada'} · {pronto} · Containers prontos: {containers}")
            else:st.dataframe([{'Pod':p.get('pod'),'Fase':p.get('fase') or 'Não informada',
                'Prontidão':'Pronto' if p.get('pod_ready') is True else 'Não pronto' if p.get('pod_ready') is False else 'Não informada',
                'Containers prontos':f"{p['containers_prontos']}/{p['total_containers']}" if p.get('containers_prontos') is not None and p.get('total_containers') is not None else 'Não informado',
                'Em encerramento':'Sim' if p.get('em_terminacao') else 'Não' if p.get('em_terminacao') is False else 'Não informado'} for p in ps],hide_index=True,width='stretch')
        if v['consultas']:
            c=v['consultas'][0];st.caption(f"Observado em {horario_utc(c.get('consultado_em_utc'))} · Namespace: {c.get('namespace')}")
    if v['metricas_consultadas']:
        st.markdown('**CPU e memória observadas**')
        if not v['metricas']:st.info('Nenhuma amostra de métricas retornada.')
        else:
            for m in v['metricas']:
                with st.container(border=True):
                    st.text(f"Pod: {m.get('pod') or 'Não informado'}\nContainer: {m.get('nome') or 'Não informado'}")
                    st.text(resumir_metrica(m))
                    if m.get('amostra_antiga'):st.warning('Esta amostra tem mais de cinco minutos. Confira o horário de coleta.')
            st.caption('Uso observado na amostra. Para avaliar saturação, é necessário comparar com os recursos configurados e com o histórico de uso.')
    for obs in v.get('diagnosticos',[]):
        st.markdown('**Investigação do Kubernetes**')
        st.caption('Estados reportados pela API, eventos disponíveis e amostras de logs '+rotulo_janela_logs(obs)+'. Motivos registrados não são uma explicação completa da falha.')
        if obs.get('janela_logs',{}).get('tipo')=='intervalo':
            st.caption('O intervalo filtra os logs retidos. Estados e eventos são observados na coleta atual; pods já removidos não são reconstruídos.')
            if obs['janela_logs'].get('fim_limitado_a_coleta'):
                st.caption('O fim solicitado ultrapassa a coleta atual. A busca termina no instante da coleta; os limites solicitado e efetivo constam na auditoria.')
        if not obs.get('pods'):st.info('Nenhum pod corresponde ao serviço e ao nome solicitados neste namespace.')
        for p in obs.get('pods',[]):
            st.markdown('**Pod investigado**');st.text(p['pod'])
            if p.get('criado_em_utc'):
                st.caption('Criação deste pod: '+horario_utc(p['criado_em_utc'])+'. A coleta não recupera pods anteriores já removidos.')
            for c in p.get('containers',[]):
                a=c.get('atual') or {};ant=c.get('anterior') or {}
                nomes={'running':'Em execução','waiting':'Aguardando','terminated':'Encerrado'}
                reinicios=c.get('reinicializacoes')
                texto=f"Container: {c['nome']} ({c.get('tipo') or 'tipo não informado'})\nEstado atual: {nomes.get(a.get('estado'),'Não informado')}"
                if a.get('motivo'):texto+=' · Motivo: '+a['motivo']
                texto+=f" · Reinicializações: {reinicios if reinicios is not None else 'não informadas'}"
                if ant:
                    texto+='\nEstado anterior: '+nomes.get(ant.get('estado'),'Não informado')
                    if ant.get('motivo'):texto+=' · Motivo: '+ant['motivo']
                    if ant.get('codigo_saida') is not None:texto+=' · Código de saída: '+str(ant['codigo_saida'])
                st.text(texto)
            for c in p.get('condicoes',[]):
                if c.get('status')=='False':
                    st.text(f"Condição {c['tipo']}: False · {c.get('motivo') or 'Motivo não informado'} · {c.get('mensagem') or ''}")
            st.markdown('**Eventos do pod**')
            if p.get('eventos'):
                st.write(f"{len(p['eventos'])} evento(s) retornado(s) nesta coleta.")
                with st.expander('Ver eventos e horários'):
                    for e in p['eventos']:
                        st.text(f"{horario_utc(e.get('ultimo_em_utc'))} · {e.get('tipo') or 'Tipo não informado'} · {e.get('motivo') or 'Motivo não informado'}\n{e.get('mensagem') or 'Mensagem não informada'}\nContagem registrada: {e.get('contagem') if e.get('contagem') is not None else 'não informada'}")
            elif p.get('eventos_status')=='ok':st.write('Nenhum evento retornado nesta coleta; eventos podem ter expirado.')
            else:st.warning('A leitura dos eventos não foi concluída. Consulte as fontes indisponíveis abaixo.')
            amostras=sinais_do_pod(p)
            positivos=[a for a in amostras if a['linhas_com_marcador']]
            if positivos:
                st.markdown('**Sinais de erro nos registros analisados**')
                st.caption('Identificação por marcadores explícitos de nível ou exceção. As linhas são evidências da leitura, sem confirmação de causa ou número de incidentes.')
                with st.expander('Ver linhas com marcadores de erro ou exceção'):
                    for a in positivos:
                        st.text(a['container']+' · '+('instância anterior' if a['anterior'] else 'instância atual'))
                        for s in a['sinais']:
                            st.caption(f"Linha {s['linha']} da {a.get('origem_linhas','amostra')} · {s['marcador']}")
                            st.code(s['texto'],language=None)
                            if s.get('texto_truncado'):st.caption('Esta linha foi exibida parcialmente por limite de tamanho.')
                        if a['limitado']:st.caption('A lista de sinais foi limitada a vinte linhas. A quantidade analisada está na auditoria; os trechos exibidos não contêm todas as ocorrências.')
            for log in p.get('logs',[]):
                titulo=('Logs anteriores' if log['anterior'] else 'Logs atuais')+' · '+log['container']
                with st.expander(titulo):
                    status=log['status']
                    if status=='ok':
                        limites=obs.get('limites',{})
                        st.caption('Logs '+rotulo_janela_logs(obs)+f": trechos selecionados de até {limites.get('linhas_por_log',100)} linhas e {limites.get('bytes_por_log',8192)//1024} KiB para exibição. Credenciais comuns recebem máscara; revise o conteúdo antes de compartilhar.")
                        if log.get('varredura'):
                            st.caption(f"{log.get('linhas_no_periodo',0)} linha(s) analisada(s) no período. A seleção prioriza o contexto dos primeiros sinais de erro; sem sinais, mostra registros recentes.")
                            if not log['varredura']['concluida']:
                                st.warning('A leitura atingiu um limite ou foi interrompida. Há registros que não foram analisados; restrinja o período e tente novamente.')
                        intervalo=intervalo_amostra_logs(log['texto'])
                        if intervalo:st.caption(intervalo)
                        st.code(log['texto'],language=None)
                    elif status=='nao_aplicavel':st.write('Não solicitado: o container informa zero reinicializações e não possui estado anterior registrado.')
                    elif status=='nao_verificado':st.write('Não há informação suficiente sobre reinicializações para solicitar logs anteriores.')
                    elif status=='vazio':st.write('Nenhuma linha retornada '+rotulo_janela_logs(obs)+'; isso não comprova ausência de erros.')
                    elif status=='sem_linhas_no_periodo':
                        st.write('A amostra lida não contém linhas com timestamp no intervalo '+rotulo_janela_logs(obs)+'. Isso não comprova ausência de logs ou erros no período completo.')
                    if log.get('linhas_sem_timestamp'):
                        st.caption(f"{log['linhas_sem_timestamp']} linha(s) sem timestamp verificável foram excluídas do recorte temporal.")
                    if log.get('linhas_fora_periodo'):
                        st.caption(f"{log['linhas_fora_periodo']} linha(s) da leitura ficaram fora do intervalo solicitado.")
                    if status not in ('ok','nao_aplicavel','nao_verificado','vazio','sem_linhas_no_periodo'):
                        st.warning('Logs indisponíveis. Veja os detalhes da falha de leitura abaixo.')
    if v['historico_consultado']:
        st.markdown('**Mensagens históricas recuperadas**')
        st.caption('Registros passados. A recuperação não comprova que essas falhas estejam ocorrendo agora.')
        if not v['historico']:st.info('Nenhuma mensagem explícita disponível nos trechos recuperados.')
        for i,g in enumerate(v['historico']):
            with st.container(border=True):
                http=f"HTTP {g['status_http']}" if g.get('status_http') is not None else 'HTTP não informado'
                st.caption(http+' · '+str(g.get('nivel') or 'Nível não informado')+(' · Fragmento' if g['fragmento'] else ''))
                st.text(g['mensagem'])
                if g['ocorrencias']:
                    ref=g['ocorrencias'][0]
                    st.caption(f"Exemplo: registro {ref['registro_id']} · {ref['horario']} · {ref['ambiente']}")
                with st.expander(f"Ver registros e horários ({len(g['ocorrencias'])} ocorrências recuperadas)"):
                    st.caption('Somente ocorrências desta recuperação; não é a frequência total na base.')
                    st.dataframe([{'Registro':str(r['registro_id']),'Horário (UTC)':r['horario'],'Aplicação':r['aplicacao'],'Ambiente':r['ambiente']} for r in g['ocorrencias']],hide_index=True,width='stretch')
                    if g.get('tipo_excecao'):st.text('Tipo registrado: '+g['tipo_excecao'])
                    refs=g['ocorrencias']
                    if refs:
                        escolhido=st.radio('Ocorrência para detalhar',range(len(refs)),
                            format_func=lambda n,refs=refs: f"Registro {refs[n]['registro_id']} · {refs[n]['horario']} · {refs[n]['ambiente']}",
                            key=f'ocorrencia-{chave}-{i}') if len(refs)>1 else 0
                        ref=refs[escolhido];det=ref.get('detalhes_origem') or {}
                        st.caption(f"Detalhes do registro {ref['registro_id']} · {ref['horario']} · {ref['aplicacao']} · {ref['ambiente']}")
                        if not det:st.info('Esta resposta não contém detalhes adicionais da origem. Uma nova consulta após reiniciar o app carregará os campos disponíveis na fonte.')
                        else:
                            st.caption('Campos do registro original, com máscara de padrões comuns de credencial. Revise antes de compartilhar.')
                            abas=st.tabs(['Exceção completa','Stack trace','Requisição e correlação'])
                            with abas[0]:
                                if det.get('excecao'):st.code(det['excecao'],language=None)
                                else:st.write('A origem não registrou o texto da exceção.')
                            with abas[1]:
                                if det.get('stack_trace'):st.code(det['stack_trace'],language=None)
                                else:st.write('A origem não registrou stack trace.')
                            with abas[2]:
                                campos=[('metodo_http','Método HTTP'),('caminho_requisicao','Caminho da requisição'),
                                    ('componente','Componente'),('subsistema','Subsistema'),('correlation_id','Correlation ID'),
                                    ('trace_id','Trace ID'),('span_id','Span ID'),('maquina','Máquina'),('processo','Processo')]
                                presentes=[(rotulo,det[campo]) for campo,rotulo in campos if det.get(campo)]
                                if presentes:
                                    for rotulo,valor in presentes:st.text(rotulo+': '+valor)
                                else:st.write('A origem não registrou contexto adicional de requisição ou correlação.')
                            if det.get('campos_limitados'):st.warning('Campos exibidos parcialmente por limite de tamanho: '+', '.join(det['campos_limitados'])+'.')
    if v['investigacoes_consultadas']:
        st.markdown('**Investigações registradas**')
        if not v['investigacoes']:
            st.info('Não encontrei investigações registradas para '+escopo.get('servico','este serviço')+' no banco e recorte consultados.')
            if not v['pods_consultados']:
                st.caption('Isso não verifica se o serviço está em execução. Para consultar os pods, pergunte: “'+escopo.get('servico','O serviço')+' está ativo?”.')
        for item in v['investigacoes']:
            st.text(f"Registro {item.get('id')}: {item.get('sintoma')}")
    for e in v['erros']:st.error(e['fonte']+': '+e['mensagem'])
    if v['limitacoes']:
        if v.get('diagnosticos'):
            with st.expander('Limites desta consulta'):
                for l in v['limitacoes']:st.write('• '+l)
        else:
            st.markdown('**Limites desta consulta**')
            for l in v['limitacoes']:st.write('• '+l)
    for campo,titulo in [('hipoteses','Hipóteses não confirmadas'),('sugestoes','Próximas verificações sugeridas')]:
        if v[campo]:
            st.markdown('**'+titulo+'**')
            for texto in v[campo]:st.text(texto)
    with st.expander('Verificação e auditoria técnica'):
        if v.get('tentativas_corrigidas'):
            st.caption('Uma tentativa com argumentos incorretos foi bloqueada e corrigida antes da conclusão. Ela permanece na trajetória abaixo e não representa uma fonte indisponível.')
        st.caption(f"Verificação: {estado['aprovadas']} afirmação(ões) com suporte estimado; {estado['bloqueadas']} omitida(s) pelos controles. Os escores não garantem verdade.")
        st.write('Fontes consultadas: '+', '.join(NOMES_FONTES.get(n,n) for n in v['fontes']))
        st.json({k:resultado.get(k) for k in ('run_id','modo','escopo','roteamento','estrategia_agente','plano','trajetoria','consultas_faltantes','auditoria')})
        if estado['motivos_bloqueio']:st.write(estado['motivos_bloqueio'])
        st.json(estado['detalhes'])
        st.text_area('Relatório técnico completo',resultado.get('resposta_tecnica',''),height=230,key='tecnico-'+chave,disabled=True)
        st.download_button('Baixar resumo',resultado['resposta'],file_name='kubeinsight-resumo.txt',mime='text/plain',key='download-'+chave)
