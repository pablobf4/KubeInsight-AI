"""Avaliação, evidências datadas e navegação dos critérios dentro do aplicativo."""
import json
import re

import streamlit as st

from kubeinsight.academia.execucao import executar_avaliacao, executar_avaliacao_nli
from kubeinsight.infraestrutura.caminhos import RAIZ_PROJETO
from kubeinsight.recuperacao.proveniencia import sanitizar
from kubeinsight.ui.funcionalidades import mostrar_erro, mostrar_implementacao


# [R5.1, R5.5, R5.6] Apresenta execução do dataset e evidencia separadamente NLI local e resultados históricos externos.
def renderizar_avaliacoes(config):
    st.header('Avaliações e rubricas')
    if config.estrategia_agente in ('langgraph', 'plan_execute', 'supervisor'):
        renderizar_langgraph()
        if not st.toggle('Mostrar também as avaliações da primeira disciplina'):
            return
    renderizar_avaliacoes_online(config)
    st.subheader('Avaliação offline do dataset')
    st.write('Execute os casos do dataset e confira ferramentas, argumentos, cobertura e conclusões proibidas.')
    if st.button('Executar avaliação offline'):
        try:
            with st.spinner('Avaliando todos os casos...'):
                st.session_state.avaliacao_atual = executar_avaliacao(config.raiz)
        except Exception as erro:
            mostrar_erro(erro)
    resultado = st.session_state.get('avaliacao_atual')
    if resultado:
        st.caption(resultado['camada'] + ' · ' + resultado['executado_em_utc'])
        cols = st.columns(3)
        cols[0].metric('Ferramentas corretas', f"{resultado['ferramentas_corretas']}/{resultado['n']}")
        cols[1].metric('Argumentos corretos', f"{resultado['argumentos_corretos']}/{resultado['n']}")
        cols[2].metric('Conclusões proibidas', resultado['conclusoes_proibidas'])
        st.dataframe([{k: v for k, v in c.items() if k not in ('trajetoria', 'cobertura')} for c in resultado['casos']], hide_index=True)
        with st.expander('Casos, cobertura e trajetórias desta execução'):
            st.json(resultado)
        st.download_button('Baixar avaliação', json.dumps(resultado, ensure_ascii=False, indent=2),
                           file_name='avaliacao-aplicacao.json', mime='application/json')
    mostrar_implementacao(executar_avaliacao, 'Executa o mesmo núcleo do chat com ferramentas e modelo DUMMY. Métricas de contrato não equivalem à qualidade semântica do LLM real.')
    with st.expander('Avaliar NLI local'):
        st.caption('Usa os splits de calibração e teste do dataset versionado e o modelo já instalado no cache. Não baixa modelos nem ajusta limiares no teste.')
        if st.button('Executar NLI local'):
            try:
                st.json(executar_avaliacao_nli(config))
            except Exception as erro:
                mostrar_erro(erro)
    with st.expander('Evidências de execuções anteriores'):
        nomes = ['integracoes.json', 'fluxo-real.json', 'recuperacao-comparacao.json',
                 'langsmith-status.json', 'langsmith-comparacao.json', 'baseline-comparacao.json',
                 'calibracao-limiares.json', 'testes-offline.json']
        nome = st.selectbox('Evidência arquivada', nomes)
        caminho = config.raiz / 'artifacts' / nome
        st.caption('Arquivo histórico: modo e data são os registrados no conteúdo. Abrir este arquivo não executa um novo experimento ou publicação no LangSmith.')
        if caminho.is_file():
            st.json(json.loads(sanitizar(caminho.read_text(encoding='utf-8'))))
        else:
            st.info('Esta evidência não está disponível nesta instalação.')
    renderizar_rubricas()


def renderizar_langgraph():
    st.subheader('LangGraph · avaliação multiagente')
    pasta = RAIZ_PROJETO / 'artifacts'
    arquivo = pasta / 'multiagente-local.json'
    if arquivo.is_file():
        dados = json.loads(arquivo.read_text(encoding='utf8'))
        st.caption('Ensaio HTTP local com ferramentas fictícias e NLI desativado. As notas medem o contrato do cenário.')
        st.dataframe([{'Caso': r['caso'], 'Resposta': r['notas']['resposta'],
                       'Passo': r['notas']['passo'], 'Trajetória': r['notas']['trajetoria'],
                       'Síntese': r['status']} for r in dados['resultados']], hide_index=True)
    plano = (RAIZ_PROJETO / 'docs/langgraph/plano.md').read_text(encoding='utf8')
    linhas = re.findall(r'^\| (\d\.\d) \| (\w+) \| (.*?) \| (.*?) \|$', plano, re.M)
    nomes = {'T': 'Testado', 'Documentado': 'Documentado', 'P': 'Parcial', 'A': 'Em aberto'}
    st.subheader(f'Conferência dos {len(linhas)} critérios')
    st.dataframe([{'Critério': n, 'Estado': nomes[estado],
                   'Evidência': re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', texto)}
                  for n, estado, _, texto in linhas], hide_index=True)
    for titulo, nome in [('Decisão humana', 'checkpoint-humano-dummy.json'),
                         ('Consenso e roteamento', 'padroes-dummy.json'),
                         ('LangGraph e CrewAI', 'auditores.json')]:
        if (pasta / nome).is_file():
            with st.expander(titulo):
                st.json(json.loads((pasta / nome).read_text(encoding='utf8')))
    pdf = RAIZ_PROJETO / 'output/pdf/pablo_caricio_de_barros_ai-agents_langgraph-multiagent.pdf'
    if pdf.is_file():
        st.download_button('Baixar relatório LangGraph', pdf.read_bytes(), file_name=pdf.name, mime='application/pdf')


def renderizar_avaliacoes_online(config):
    """Exibe métricas locais e o estado real de envio, sem novas consultas ao serviço."""
    st.subheader('Avaliação automática do uso')
    if not (config.langsmith_tracing and config.langsmith_avaliacao):
        st.caption('Para avaliar as conversas, habilite LANGSMITH_TRACING e LANGSMITH_EVALUATION no .env e reinicie a aplicação.')
        return
    st.caption('Cada consulta gera métricas em segundo plano no LangSmith e uma pergunta no dataset de uso. As respostas não são gabaritos revisados.')
    st.button('Atualizar avaliações')
    pasta = config.raiz / 'data' / 'avaliacoes'
    caminhos = sorted(pasta.glob('*.json'), key=lambda p: p.stat().st_mtime, reverse=True)[:20]
    relatorios = []
    for caminho in caminhos:
        try:
            relatorios.append(json.loads(caminho.read_text(encoding='utf-8')))
        except (OSError, ValueError):
            continue
    if not relatorios:
        st.info('Envie uma pergunta pelo chat para criar a primeira avaliação automática.')
        return
    st.dataframe([dict(Data=r['iniciado_em_utc'], Modo=r['modo'], Envio=r['status_envio'],
        **{k: m['score'] for k, m in r['metricas'].items()}) for r in relatorios], hide_index=True)
    for campo, titulo in (('dataset_url', 'Abrir dataset de uso'), ('projeto_url', 'Abrir execuções e feedbacks')):
        url = next((r[campo] for r in relatorios if r.get(campo) and r.get('modo') == config.modo), None)
        if url:
            st.link_button(titulo, url)
    st.caption('Valores vazios são métricas não aplicáveis, como NLI indisponível ou ausência de citações. As métricas não certificam a correção semântica da resposta.')
    with st.expander('Detalhes da última avaliação automática'):
        st.json(relatorios[0])


# [R5.1, R5.5, R5.6] Relaciona cada critério à área, implementação, instrução de teste e limite de evidência.
def renderizar_rubricas():
    st.subheader('Mapa das 29 rubricas')
    dados = json.loads((RAIZ_PROJETO / 'docs/rubricas.json').read_text(encoding='utf-8'))
    st.caption('Conferência com o enunciado original: 23 critérios com evidência e 6 parciais. Evidências externas anteriores são históricas; a aceitação acadêmica depende do professor.')
    st.dataframe([dict(ID=c['id'], Critério=c['criterio'], Estado=c['status'],
                       Área=c.get('area', 'Documentação'), Implementação=c['arquivo'])
                  for c in dados['criterios']], hide_index=True)
    criterio = st.selectbox('Critério para inspecionar', dados['criterios'],
                           format_func=lambda c: c['id'] + ' — ' + c['criterio'])
    st.write(criterio.get('criterio_oficial', criterio['criterio']))
    st.write(criterio.get('como_testar', criterio['local']))
    st.caption(criterio['justificativa'])
    if criterio.get('auditoria'):
        st.caption('Próximo passo: ' + criterio['auditoria']['proximo'])
    st.write('Evidência registrada: ' + criterio['evidencia'])
    fonte = (RAIZ_PROJETO / criterio['arquivo']).resolve()
    if fonte.is_relative_to(RAIZ_PROJETO) and fonte.suffix in ('.py', '.md') and fonte.is_file():
        with st.expander('Ler implementação ou fundamentação'):
            conteudo = fonte.read_text(encoding='utf-8')
            if fonte.suffix == '.py':
                st.code(conteudo, language='python')
            else:
                st.markdown(conteudo)
    relatorio = RAIZ_PROJETO / 'output/pdf/pablo_caricio_de_barros_ai-agents_langchain-agents.pdf'
    if relatorio.is_file():
        st.download_button('Baixar relatório PDF revisado', relatorio.read_bytes(),
                           file_name=relatorio.name, mime='application/pdf')
