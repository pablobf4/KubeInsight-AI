"""Inspeção e reprodução da recuperação no índice histórico existente."""
from langchain_core.documents import Document

from kubeinsight.recuperacao.indice import ler_geracao, carregar_v2
from kubeinsight.recuperacao.evidencias import recuperar_evidencias, extrair_mensagem_erro
from kubeinsight.recuperacao.proveniencia import sanitizar
from kubeinsight.recuperacao.ranking import buscar_mensagens, VERSAO_RANKING


CONSULTAS = {
    'original': 'O login dá erro interno em vez de avisar que a senha está errada. Quero encontrar registros dessa falha.',
    'reescrita': 'Falha interna de autenticação no login, com status HTTP 500 e exceção durante a validação da credencial.',
}


# [R4.5] Localiza a geração v2 existente sem reconstruir o índice histórico.
def pasta_historica(config):
    pasta = config.raiz / config.indice
    return pasta if (pasta / 'atual.json').exists() else pasta.parent / 'logs_v2'


# [R4.5] Valida manifesto, documentos e quantidade de vetores e informa ausência de índice.
def inspecionar_historico(config):
    pasta = pasta_historica(config)
    if not (pasta / 'atual.json').exists():
        return dict(disponivel=False, motivo='Índice v2 ausente; prepare a migração pelo guia operacional.')
    manifesto, docs, indice = ler_geracao(pasta)
    return dict(disponivel=True, manifesto=manifesto, documentos=len(docs), vetores=indice.ntotal)


# [R4.5] Reexecuta a expansão local, usando um seed do ranking histórico arquivado.
def reproduzir_expansao(config):
    """Reexecuta a expansão local, usando um seed do ranking histórico arquivado."""
    _, dados, _ = ler_geracao(pasta_historica(config))
    documentos = [Document(page_content=d['texto'], metadata=d['metadata']) for d in dados]
    seed = next((d for d in documentos if d.metadata['conteudo_id'].startswith('f6f3196df36b')), None)
    if seed is None:
        return dict(disponivel=False, motivo='Seed da comparação arquivada não existe nesta geração.')
    resultado = recuperar_evidencias([(seed, .5558)], documentos,
                                    aplicacao='LicitaSoft.Auth', ambiente='Homolog')
    return dict(disponivel=True, origem_seed='ranking histórico arquivado; busca não reexecutada',
                alvo_encontrado=any(e['conteudo_id'].startswith('8def3c174d0d') for e in resultado['evidencias']),
                documentos=[e['conteudo_id'] for e in resultado['evidencias']],
                contexto_limitado=resultado['contexto_limitado'])


# [R4.5] Compara o ranking vetorial e o de mensagens, sem filtros extras; exige modo real.
def comparar_recuperacao(config):
    """Mesma consulta/índice: top-3 vetorial, top-3 final e expansão vetorial separados."""
    if config.modo != 'real':
        raise ValueError('A comparação semântica requer modo real e embeddings OpenAI.')
    from langchain_openai import OpenAIEmbeddings
    manifesto, dados, _ = ler_geracao(pasta_historica(config))
    embeddings = OpenAIEmbeddings(model=manifesto['modelo_embeddings'], max_retries=0,
                                 request_timeout=config.timeout)
    indice, _ = carregar_v2(pasta_historica(config), embeddings)
    documentos = [Document(page_content=d['texto'], metadata=d['metadata']) for d in dados]
    saida = {}
    from langsmith import tracing_context
    with tracing_context(enabled=False):
        for nome, pergunta in CONSULTAS.items():
            busca = buscar_mensagens(indice, pergunta, documentos)
            pares = busca['vetorial_top3']
            finais = busca['resultados']
            expandido = recuperar_evidencias(pares[:1], documentos)
            saida[nome] = dict(
                consulta=pergunta,
                metodo=VERSAO_RANKING,
                esperado_no_top3=any(d.metadata['conteudo_id'].startswith('8def3c174d0d') for d, _ in finais),
                documentos=[dict(ranking, mensagem=sanitizar(extrair_mensagem_erro(doc.page_content) or ''),
                                  referencias_vinculadas=len(doc.metadata['referencias']))
                            for ranking,(doc,_) in zip(busca['ranking'],finais)],
                vetorial_puro=dict(esperado_no_top3=any(d.metadata['conteudo_id'].startswith('8def3c174d0d') for d, _ in pares),
                    documentos=[dict(conteudo_id=d.metadata['conteudo_id'], distancia_l2=float(s)) for d, s in pares]),
                expansao_top1=dict(alvo_encontrado=any(e['conteudo_id'].startswith('8def3c174d0d') for e in expandido['evidencias']),
                                  documentos=[e['conteudo_id'] for e in expandido['evidencias']]),
            )
    return saida
