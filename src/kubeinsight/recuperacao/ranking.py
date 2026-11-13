"""Ranking de mensagens ligadas às ocorrências encontradas no índice existente."""
from copy import deepcopy
from kubeinsight.recuperacao.evidencias import (
    chave_registro, extrair_mensagem_erro, ordenar_referencias,
)

VERSAO_RANKING = 'mensagens-por-ocorrencia-v1'


def buscar_mensagens(indice, pergunta, documentos, *, filtro=None, k=3,
                     max_candidatos=12, max_referencias=5):
    """Promove mensagens da mesma ocorrência, sem confundir a distância com a posição.

    As referências de ``documentos`` devem estar previamente recortadas por
    ambiente/período. O menor rank de um trecho da ocorrência orienta a ordem;
    a distância exibida continua sendo a do próprio documento, sem copiá-la
    do contexto que motivou sua promoção. Não usa IDs-alvo nem muda o índice.
    """
    if k < 1 or max_candidatos < k or max_referencias < 1:
        raise ValueError('Limites de recuperação inválidos.')
    elegiveis = {d.metadata['conteudo_id']: d for d in documentos
                 if d.metadata.get('referencias') and (filtro is None or filtro(d.metadata))}
    if not elegiveis:
        return dict(resultados=[], vetorial_top3=[], ranking=[], versao=VERSAO_RANKING)

    # FAISS já consulta fetch_k=ntotal para filtrar antes do top-k. Manter as
    # distâncias dos demais trechos evita atribuir ao promovido o score do seed.
    total = int(indice.index.ntotal)
    pares = indice.similarity_search_with_score(pergunta, k=total, filter=filtro, fetch_k=total)
    vetoriais = [(elegiveis[d.metadata['conteudo_id']], float(s)) for d, s in pares
                 if d.metadata['conteudo_id'] in elegiveis]
    distancias = {d.metadata['conteudo_id']: s for d, s in vetoriais}
    por_registro = {}
    for documento in elegiveis.values():
        if extrair_mensagem_erro(documento.page_content) is None:
            continue
        for ref in documento.metadata['referencias']:
            chave = chave_registro(documento.metadata['aplicacao'], ref)
            por_registro.setdefault(chave, {})[documento.metadata['conteudo_id']] = documento

    propostas = {}
    for posicao, (seed, _) in enumerate(vetoriais[:max_candidatos], start=1):
        chaves = {chave_registro(seed.metadata['aplicacao'], ref)
                  for ref in ordenar_referencias(seed.metadata['referencias'])[:max_referencias]}
        mensagens = {}
        for ref in ordenar_referencias(seed.metadata['referencias'])[:max_referencias]:
            chave = chave_registro(seed.metadata['aplicacao'], ref)
            mensagens.update(por_registro.get(chave, {}))
        if extrair_mensagem_erro(seed.page_content) is not None:
            mensagens[seed.metadata['conteudo_id']] = seed
        # Sem mensagem vinculada, conserva o contexto em vez de inventar uma.
        candidatos = mensagens or {seed.metadata['conteudo_id']: seed}
        for cid, documento in candidatos.items():
            if cid not in distancias:
                continue
            chave = (posicao, distancias[cid], cid)
            if cid not in propostas or chave < propostas[cid]['chave']:
                selecionado = deepcopy(documento)
                selecionado.metadata['total_referencias_recorte'] = len(documento.metadata['referencias'])
                selecionado.metadata['referencias'] = [ref for ref in documento.metadata['referencias']
                    if chave_registro(documento.metadata['aplicacao'], ref) in chaves]
                propostas[cid] = dict(chave=chave, documento=selecionado,
                    candidato_origem=seed.metadata['conteudo_id'], posicao_vetorial_origem=posicao,
                    criterio='mensagem_da_mesma_ocorrencia' if cid != seed.metadata['conteudo_id'] else 'candidato_vetorial')
    selecionados = sorted(propostas.values(), key=lambda p: p['chave'])[:k]
    return dict(versao=VERSAO_RANKING, vetorial_top3=vetoriais[:k],
        resultados=[(p['documento'], distancias[p['documento'].metadata['conteudo_id']]) for p in selecionados],
        ranking=[dict(conteudo_id=p['documento'].metadata['conteudo_id'],
                      distancia_l2=distancias[p['documento'].metadata['conteudo_id']],
                      candidato_origem=p['candidato_origem'],
                      posicao_vetorial_origem=p['posicao_vetorial_origem'], criterio=p['criterio'])
                 for p in selecionados])
