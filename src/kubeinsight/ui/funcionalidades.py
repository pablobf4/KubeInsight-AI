"""Telas de trabalho em lote, caderno de conhecimento e manutenção da recuperação."""
import inspect
import json

import streamlit as st
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.exceptions import OutputParserException

from kubeinsight.aplicacao import lotes, conhecimento
from kubeinsight.aplicacao import registros
from kubeinsight.dominio.consultas import Consulta
from kubeinsight.recuperacao import comparacao
from kubeinsight.ui.respostas import renderizar_resposta
from kubeinsight.aplicacao.resumo_usuario import nome_servico,construir_resumo_usuario,resumo_para_texto


# [apoio R1.5, R3.4, R4.5, R5.5] Exibe a função efetivamente utilizada e sua explicação para inspeção acadêmica.
def mostrar_implementacao(funcao, explicacao):
    if not st.session_state.get('opcoes_avancadas'):
        return
    with st.expander('Conceito e implementação'):
        st.write(explicacao)
        st.caption(funcao.__module__ + '.' + funcao.__name__)
        st.code(inspect.getsource(funcao), language='python')


# [apoio R1.5, R3.4, R4.5, R5.5] Mostra o tipo da falha sem expor o texto completo de uma exceção potencialmente sensível.
def mostrar_erro(erro):
    st.error('Não consegui concluir esta ação. Confira os campos preenchidos e tente novamente. Se continuar, peça ajuda ao responsável pelo ambiente.')
    if st.session_state.get('opcoes_avancadas'):
        st.caption('Informação para suporte: ' + type(erro).__name__)


# [apoio R1.5, R3.4, R4.5, R5.5] Oferece batch, resultados concluídos por stream e inspeção do plano determinístico.
def renderizar_lotes(config):
    st.header('Verificar vários serviços')
    st.write('Escreva uma pergunta por linha. Cada pergunta é tratada separadamente, sem misturar as conversas.')
    texto = st.text_area('Consultas', 'Consulte pods do auth em Homolog\nConsulte métricas do worker-email em Homolog')
    formato = st.radio('Como você quer acompanhar?', ['Paralelo (batch)', 'Acompanhar (stream)'],
        format_func=lambda f: 'Receber os resultados juntos' if f == 'Paralelo (batch)' else 'Acompanhar uma consulta de cada vez')
    st.caption('Os resultados aparecem quando cada consulta estiver concluída.')
    if st.button('Executar consultas'):
        try:
            perguntas = texto.splitlines()
            if formato == 'Paralelo (batch)':
                with st.spinner('Executando consultas independentes...'):
                    resultados = lotes.executar_lote(config, perguntas, st.session_state.sessao)
            else:
                resultados = []
                # [apoio R1.5, R3.4, R4.5, R5.5] Publica apenas o estado de consultas concluídas, sem transmitir rascunhos não verificados.
                def progresso():
                    for resultado in lotes.acompanhar_lote(config, perguntas, st.session_state.sessao):
                        resultados.append(resultado)
                        yield f"Consulta {len(resultados)} concluída: {resultado['status']}\n\n"
                st.write_stream(progresso())
            st.session_state.resultado_lote = resultados
        except Exception as erro:
            mostrar_erro(erro)
    resultados = st.session_state.get('resultado_lote', [])
    if resultados:
        resumo = lotes.resumir_lote(resultados)
        estados = {'validada': 'Consulta com análise', 'inconclusiva': 'Análise não confirmada',
                   'parcial': 'Consulta incompleta', 'esclarecimento': 'Precisa de mais informação'}
        st.dataframe([{'Serviço': nome_servico(r.get('servico')), 'Resultado': estados.get(r['status'], 'Ver detalhes')}
                      for r in resumo['estados']], hide_index=True)
        if st.session_state.get('opcoes_avancadas'):
            st.json(resumo['totais'])
        for i, resultado in enumerate(resultados):
            with st.expander('Resultado da consulta ' + str(i + 1)):
                renderizar_resposta(resultado, 'lote-' + resultado.get('run_id', str(i)))
        exportacao = '\n\n---\n\n'.join(resumo_para_texto(construir_resumo_usuario(r)) if r.get('visao') else r['resposta'] for r in resultados)
        st.download_button('Salvar resultados', exportacao, file_name='resultados-consultas.txt', mime='text/plain')
    mostrar_implementacao(lotes.executar_lote, 'LCEL batch executa consultas independentes; RunnableParallel compõe o painel comparativo. stream entrega resultados concluídos.')
    if st.session_state.get('opcoes_avancadas'):
        with st.expander('Planejar e validar uma consulta'):
            pergunta = st.text_input('Pergunta para planejar', 'Consulte pods do auth em Homolog')
            if st.button('Comparar LCEL e composição imperativa'):
                try:
                    plano = lotes.comparar_planos(config, pergunta)
                    st.session_state.plano_json = json.dumps(plano['lcel'], ensure_ascii=False, indent=2)
                    st.json(plano)
                except Exception as erro:
                    mostrar_erro(erro)
            valor = st.text_area('Plano JSON', key='plano_json')
            if st.button('Validar JSON do plano'):
                try:
                    plano = Consulta.model_validate(JsonOutputParser().invoke(valor))
                    st.success('JSON e contrato de consulta válidos.')
                    st.json(plano.model_dump())
                except (OutputParserException, ValueError):
                    st.error('Plano inválido: confira a sintaxe JSON e os campos obrigatórios.')


# [apoio R1.5, R3.4, R4.5, R5.5] Coordena notas, conversa com buffer e consultas locais; o caderno não é o executor principal.
def renderizar_conhecimento(config):
    st.header('Minhas anotações')
    st.write('Guarde informações de uma investigação e faça perguntas sobre elas. As anotações ficam associadas a esta conversa.')
    if config.modo == 'demo':
        st.info('Você está experimentando respostas de exemplo, montadas a partir das anotações.')
    else:
        st.caption('Salvar, buscar e conversar usa os serviços de IA configurados para este ambiente.')
    sessao = st.session_state.sessao
    info = conhecimento.inspecionar_conhecimento(config, sessao)
    padrao = '\n\n'.join(info.get('anotacoes', ['CPU é medida em milicores.', 'Senha inválida é uma mensagem histórica; não comprova falha atual.']))
    texto = st.text_area('Anotações (separe por linha em branco)', padrao, height=150)
    if st.button('Salvar anotações'):
        try:
            st.session_state.atualizacao_conhecimento = conhecimento.salvar_anotacoes(config, sessao, texto)
            st.rerun()
        except Exception as erro:
            mostrar_erro(erro)
    if 'atualizacao_conhecimento' in st.session_state:
        st.success('Anotações salvas nesta conversa.')
        if st.session_state.get('opcoes_avancadas'):
            st.json(st.session_state.atualizacao_conhecimento)
    info = conhecimento.inspecionar_conhecimento(config, sessao)
    if info['disponivel']:
        st.caption(f"{len(info['anotacoes'])} anotação(ões) disponível(is) nesta conversa")
        pergunta = st.text_input('Pergunta sobre as anotações', 'Como a CPU é medida?')
        memoria = 'buffer'
        if st.session_state.get('opcoes_avancadas'):
            memoria = st.selectbox('Memória da conversa', ['buffer', 'janela', 'vetorial'],
                                  format_func=lambda m: {'buffer': 'Buffer persistido', 'janela': 'Janela curta', 'vetorial': 'Referências por busca vetorial'}[m])
        if st.button('Buscar referências'):
            try:
                st.session_state.busca_caderno = conhecimento.buscar_anotacoes(config, sessao, pergunta)
            except Exception as erro:
                mostrar_erro(erro)
        if st.button('Conversar sobre as anotações'):
            try:
                st.session_state.resposta_caderno = conhecimento.conversar_sobre_anotacoes(config, sessao, pergunta, memoria=memoria)
            except Exception as erro:
                mostrar_erro(erro)
        if 'busca_caderno' in st.session_state:
            busca = st.session_state.busca_caderno
            st.markdown('**Anotações relacionadas à pergunta**')
            for item in busca['resultados']:
                st.text(item['texto'])
            if st.session_state.get('opcoes_avancadas'):
                st.json(busca)
        if 'resposta_caderno' in st.session_state:
            resposta = st.session_state.resposta_caderno
            st.caption('Resposta baseada nas suas anotações. Ela não verifica como o serviço está funcionando agora.')
            if resposta['modo']=='demo':
                st.text('Exemplo de resposta: ' + ' '.join(r['texto'] for r in resposta['referencias']['resultados']))
            else:
                st.text(resposta['resposta'])
            if st.session_state.get('opcoes_avancadas'):
                st.json({k: v for k, v in resposta.items() if k != 'resposta'})
        with st.expander('Recuperar uma versão das anotações'):
            versao = st.selectbox('Versão salva', info['versoes'],
                format_func=lambda v: 'Versão atual' if v==info['manifesto']['versao'] else 'Outra versão salva ('+str(info['versoes'].index(v)+1)+')')
            if st.button('Recuperar estas anotações'):
                try:
                    conhecimento.restaurar_conhecimento(config, sessao, versao)
                    st.rerun()
                except Exception as erro:
                    mostrar_erro(erro)
    mostrar_implementacao(conhecimento.conversar_sobre_anotacoes,
                         'ConversationChain e ConversationBufferMemory usam histórico SQLite. A janela limita o contexto; a opção vetorial seleciona notas via FAISS. Salvar repetidamente reutiliza vetores e versões anteriores permitem rollback.')
    with st.expander('Anotar uma investigação'):
        st.caption('Guarde o que observou e consulte depois pelo nome do serviço. Essas anotações não confirmam a causa de uma falha.')
        servico = st.selectbox('Serviço do registro', list(config.servicos))
        sintoma = st.text_input('Sintoma observado')
        evidencias = st.text_area('Evidências do registro')
        if st.button('Registrar investigação local'):
            try:
                registro = registros.registrar_investigacao(config, servico, sintoma, evidencias)
                st.success('Investigação salva para '+nome_servico(registro['servico'])+'.')
            except Exception as erro:
                mostrar_erro(erro)
        pergunta_registro = st.text_input('Consulta dos registros locais', 'Investigações do auth em Homolog')
        if st.button('Consultar investigações locais'):
            try:
                consulta = registros.consultar_registros(config, pergunta_registro)
                for item in consulta['resultado'].get('investigacoes',[]):
                    st.text(item.get('sintoma',''))
                    st.text(item.get('evidencias',''))
                if not consulta['resultado'].get('investigacoes'):
                    st.info('Não encontrei anotações de investigação para esta consulta.')
                if st.session_state.get('opcoes_avancadas'):
                    st.json(consulta)
            except Exception as erro:
                mostrar_erro(erro)


# [apoio R1.5, R3.4, R4.5, R5.5] Permite inspecionar o índice existente e distinguir expansão local de nova busca semântica.
def renderizar_recuperacao(config):
    st.header('Recuperação e índice histórico')
    st.write('Inspecione o índice existente e compare consultas. Anotações pessoais ficam em um índice separado.')
    try:
        info = comparacao.inspecionar_historico(config)
        st.json(info)
        if info['disponivel']:
            if st.button('Reproduzir expansão local'):
                st.json(comparacao.reproduzir_expansao(config))
            st.caption('A expansão local utiliza um seed do ranking arquivado; não reexecuta a busca semântica. A comparação abaixo faz novas chamadas de embeddings no modo real.')
            st.json(comparacao.CONSULTAS)
            if st.button('Comparar consultas com embeddings', disabled=config.modo != 'real'):
                resultado = comparacao.comparar_recuperacao(config)
                st.dataframe([dict(Consulta=nome, Top3_vetorial=r['vetorial_puro']['esperado_no_top3'],
                    Top3_mensagens=r['esperado_no_top3'], Expansao_top1_vetorial=r['expansao_top1']['alvo_encontrado'])
                    for nome,r in resultado.items()], hide_index=True)
                st.json(resultado)
    except Exception as erro:
        mostrar_erro(erro)
    st.caption('A reescrita usa HTTP 500 como alvo experimental explícito, não como fato inferido. O top-3 vetorial, o top-3 final de mensagens e a expansão são medições distintas.')
    mostrar_implementacao(comparacao.comparar_recuperacao, 'Compara o ranking vetorial com o ranking de mensagens da mesma ocorrência, no mesmo índice e sem filtros extras. A distância exibida pertence ao próprio trecho; a expansão do top-1 vetorial é medida separadamente.')
