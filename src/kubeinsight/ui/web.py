"""Composição da interface web sobre o mesmo fluxo utilizado pela CLI."""
import json
import uuid
from dataclasses import asdict
from pathlib import Path

import streamlit as st

from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.infraestrutura.configuracao import Configuracao
from kubeinsight.ui.respostas import renderizar_resposta
from kubeinsight.ui.sessao import (
    garantir_sessao, reiniciar_sessao, registrar_pergunta, registrar_resposta,
)


# [R5.5] Reutiliza conexões somente quando toda configuração pública coincide.
@st.cache_resource
def conectar(configuracao_json):
    """Reutiliza conexões somente quando toda configuração pública coincide."""
    dados = json.loads(configuracao_json)
    dados['raiz'] = Path(dados['raiz'])
    return criar_conversa(Configuracao(**dados))


# [R5.5] Reexibe os resultados já obtidos sem consultar novamente as fontes externas.
def renderizar_historico():
    for item in st.session_state.mensagens:
        with st.chat_message(item['role']):
            if item['role'] == 'user':
                st.text(item['texto'])
            elif 'resultado' in item:
                renderizar_resposta(
                    item['resultado'], item['resultado'].get('run_id', str(id(item)))
                )
            else:
                with st.expander('Resposta anterior ao novo formato'):
                    st.text(item.get('texto', ''))
    if not st.session_state.mensagens:
        st.info('Diga qual serviço deseja verificar ou peça uma verificação geral. Para registros históricos, informe também o ambiente na pergunta.')
        with st.expander('O que posso perguntar?'):
            for exemplo in (
                'Pesquisa de preço está ativo?',
                'Investigue pesquisa de preço.',
                'Existe algum erro em algum pod hoje?',
                'Quanto de memória ele está usando?',
                'Consulte os erros anteriores do auth em Homolog.',
            ):
                st.write('• ' + exemplo)


# [R5.5] Monta a navegação, a configuração, o cache de dependências e o envio da pergunta ao núcleo.
def main():
    st.set_page_config(page_title='KubeInsight AI', page_icon='🔎', layout='centered')
    st.title('KubeInsight AI')
    st.caption('Pergunte sobre seus serviços e entenda o que aconteceu, com os registros disponíveis.')
    config = Configuracao.do_ambiente()
    garantir_sessao(st.session_state)
    navegacao = st.sidebar.radio('O que você quer fazer?', ['Conversar', 'Várias consultas', 'Minhas anotações'])
    area = {'Conversar': 'Assistente', 'Várias consultas': 'Consultas em lote',
            'Minhas anotações': 'Memória e conhecimento'}[navegacao]
    avancado = st.sidebar.toggle('Opções avançadas', value=False, key='opcoes_avancadas',
                                help='Configuração técnica, avaliações e material acadêmico.')
    if avancado:
        ferramenta = st.sidebar.selectbox('Ferramenta avançada', ['Nenhuma', 'Busca e índice', 'Avaliações e rubricas'])
        if ferramenta != 'Nenhuma':
            area = 'Recuperação e índice' if ferramenta == 'Busca e índice' else ferramenta
        config.estrategia_agente = st.sidebar.selectbox(
            'Estratégia de execução', ['tools', 'react'], index=['tools', 'react'].index(config.estrategia_agente),
            format_func=lambda e: 'Function calling' if e == 'tools' else 'ReAct',
        )
        with st.sidebar.expander('Conexão e sessão'):
            st.write('Modo: ' + config.modo.upper())
            st.caption('Sessão: ' + st.session_state.sessao)
            st.caption('Namespace: ' + config.namespace)
            st.caption('LangSmith: ' + (config.langsmith_project if config.langsmith_tracing else 'desativado'))
            if config.langsmith_tracing:
                st.link_button('Abrir LangSmith', 'https://smith.langchain.com')
                st.caption('Avaliação automática: ' + ('habilitada' if config.langsmith_avaliacao else 'desativada'))
    if config.modo == 'demo':
        st.info('Você está usando dados de exemplo. Eles não representam o seu ambiente real.')
    if area != 'Assistente':
        if area == 'Avaliações e rubricas':
            from kubeinsight.ui.avaliacoes import renderizar_avaliacoes
            renderizar_avaliacoes(config)
        else:
            from kubeinsight.ui.funcionalidades import renderizar_lotes, renderizar_conhecimento, renderizar_recuperacao
            {'Consultas em lote': renderizar_lotes, 'Memória e conhecimento': renderizar_conhecimento,
             'Recuperação e índice': renderizar_recuperacao}[area](config)
        return
    if st.sidebar.button('Nova conversa'):
        reiniciar_sessao(st.session_state)
        st.rerun()
    try:
        conversa = conectar(json.dumps(asdict(config), sort_keys=True, default=str))
    except Exception as erro:
        st.error('Não consegui preparar a consulta. Peça ao responsável pelo ambiente para verificar as configurações de conexão.')
        with st.expander('Informação para suporte'):
            st.text(type(erro).__name__)
        st.stop()

    renderizar_historico()
    if pergunta := st.chat_input('Escreva o que você quer verificar...'):
        registrar_pergunta(st.session_state, pergunta)
        with st.chat_message('user'):
            st.text(pergunta)
        with st.chat_message('assistant'), st.spinner('Buscando as informações disponíveis...'):
            resultado = conversa.invoke(pergunta, sessao=st.session_state.sessao)
            renderizar_resposta(resultado, resultado.get('run_id', str(uuid.uuid4())))
            registrar_resposta(st.session_state, resultado)
