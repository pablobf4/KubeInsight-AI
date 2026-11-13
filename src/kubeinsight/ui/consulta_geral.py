"""Panorama acessível com evidências por serviço e cobertura explícita."""
from kubeinsight.aplicacao.resumo_usuario import horario_amigavel


# [R4.2, R5.1, R5.5] Mostra primeiro quem apresentou sinais, preservando resultados incompletos e os detalhes de origem.
def renderizar_consulta_geral(resultado,chave):
    import streamlit as st
    st.subheader('Verificação geral dos serviços')
    if resultado['modo']=='demo':st.caption('Exemplo com dados fictícios')
    totais=resultado['totais']
    if resultado['status']=='parcial':
        st.warning('A verificação ficou incompleta. Confira quais serviços não puderam ser totalmente verificados.')
    if totais['com_sinais_de_erro']:
        st.warning(f"Encontrei sinais de erro em {totais['com_sinais_de_erro']} serviço(s).")
    else:
        st.info('Não encontrei marcadores de erro nos registros que consegui analisar. Isso não comprova ausência de falhas.')
    st.caption('A consulta geral considera os serviços cadastrados na conexão atual.')
    janela=resultado['janela_logs']
    st.caption('Registros de '+horario_amigavel(janela['inicio_utc'])+' até '+horario_amigavel(janela['fim_utc'])+' · Brasília')
    cols=st.columns(3)
    cols[0].metric('Serviços consultados',f"{totais['verificados']}/{totais['servicos']}")
    cols[1].metric('Pods encontrados',totais['pods'])
    cols[2].metric('Leituras incompletas',totais['incompletos'])
    st.dataframe([{'Serviço':r['nome'],'Resultado':r['situacao'],
        'Pods':len(r['pods']),'Linhas com sinais de erro':r['linhas_com_marcador'],
        'Leitura completa':'Sim' if not r['incompleto'] else 'Não'} for r in resultado['resultados_gerais']],
        hide_index=True,width='stretch')
    for item in resultado['resultados_gerais']:
        if item['linhas_com_marcador'] or item['estado_requer_atencao']:
            st.markdown('**'+item['nome']+'**')
            for pod in item['pods']:
                if pod['linhas_com_marcador'] or pod['pronto'] is False:
                    st.text(pod['pod'])
                    for descricao in pod['descricoes'][:3]:st.write(descricao)
                    if pod['pronto'] is False:st.write('O pod não estava pronto para receber solicitações na consulta.')
        with st.expander('Ver detalhes · '+item['nome']):
            st.write(item['situacao'])
            if not item['consultado']:
                st.write('O limite da consulta geral foi atingido. Consulte esse serviço individualmente.')
                continue
            observacao=item['observacao']
            if observacao.get('erro'):st.write(observacao['erro'])
            for erro in observacao.get('erros',[]):st.text(erro.get('mensagem','Leitura não concluída.'))
            if item['incompleto']:
                st.warning('Há dados que não puderam ser verificados. Uma leitura incompleta pode conter sinais de erro.')
            for pod in item['pods']:
                st.text('Pod: '+pod['pod']+' · Estado: '+str(pod['fase'] or 'Não informado'))
                for amostra in pod['amostras']:
                    if amostra['sinais']:
                        st.caption(amostra['container']+' · '+('execução anterior' if amostra['anterior'] else 'execução atual'))
                    for sinal in amostra['sinais']:
                        st.code(sinal['texto'],language=None)
                    if amostra['limitado']:st.caption('A lista de sinais foi resumida; pode haver outras ocorrências nos registros analisados.')
            if st.toggle('Mostrar trechos dos registros',value=False,key='logs-geral-'+chave+'-'+item['servico']):
                for pod in observacao.get('pods',[]):
                    for log in pod.get('logs',[]):
                        if log.get('texto'):
                            st.caption(pod['pod']+' · '+log['container']+' · '+('execução anterior' if log.get('anterior') else 'execução atual'))
                            st.code(log['texto'],language=None)
    st.caption('As quantidades são linhas com marcadores, não o número de incidentes. Estar em execução ou não ter registros disponíveis não garante funcionamento sem falhas. Pods removidos, logs rotacionados e serviços fora do cadastro ficam fora da cobertura.')
    st.write('Para aprofundar, informe o serviço: “Investigue o pod api hoje”.')
    st.download_button('Salvar verificação geral',resultado['resposta'],file_name='verificacao-geral.txt',
        mime='text/plain',key='salvar-geral-'+chave)
