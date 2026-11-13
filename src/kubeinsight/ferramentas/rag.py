"""Recuperação no índice local confiável v1, sem recriar embeddings de documentos."""
import json
from datetime import datetime, timezone
from pathlib import Path
from langchain_community.vectorstores import FAISS
from langchain_core.tools import tool
from langchain_openai import OpenAIEmbeddings
from kubeinsight.recuperacao.evidencias import recuperar_evidencias
from kubeinsight.recuperacao.proveniencia import carregar_catalogo, enriquecer_referencias
from kubeinsight.recuperacao.ranking import buscar_mensagens


# [R2.6, R4.4, R4.5] Carrega somente índice próprio com confiança explícita; não gera vetores.
def criar_ferramenta_rag(pasta_indice: str | Path, *, confiar_indice=False, caminho_origem=None):
    """Carrega somente índice próprio com confiança explícita; não gera vetores.

    Embedding apenas da consulta usa OpenAI. Busca L2: menor distância não
    equivale a probabilidade de relevância. Origem estruturada é opcional.
    """
    pasta = Path(pasta_indice).resolve()
    v2=(pasta/'atual.json').is_file()
    if not v2 and not confiar_indice:
        raise ValueError('Índice pickle exige confiança explícita na procedência local.')
    for nome in (() if v2 else ('configuracao.json', 'index.faiss', 'index.pkl')):
        if not (pasta / nome).is_file():
            raise FileNotFoundError(f'Arquivo ausente: {pasta / nome}')
    if v2:
        from kubeinsight.recuperacao.indice import ler_geracao
        cfg,_,_=ler_geracao(pasta)
    else:cfg = json.loads((pasta / 'configuracao.json').read_text(encoding='utf-8'))
    embeddings = OpenAIEmbeddings(model=cfg['modelo_embeddings'], request_timeout=30, max_retries=0)
    # Apenas índice produzido e controlado pelo próprio projeto: contém pickle.
    if v2:
        from kubeinsight.recuperacao.indice import carregar_v2
        indice,cfg=carregar_v2(pasta,embeddings)
    else:indice = FAISS.load_local(str(pasta), embeddings, allow_dangerous_deserialization=True)
    if indice.index.ntotal <= 0 or indice.index.d != cfg['dimensoes']:
        raise ValueError('Índice vazio ou dimensão incompatível.')
    documentos = [indice.docstore.search(i) for i in indice.index_to_docstore_id.values()]
    catalogo = carregar_catalogo(caminho_origem) if caminho_origem else {}
    for doc in documentos:
        if not hasattr(doc, 'metadata') or not {'conteudo_id','aplicacao','tipo_excecao','referencias'} <= doc.metadata.keys():
            raise ValueError('Documento inválido no índice.')
        if not doc.metadata['referencias'] or any('registro_id' not in r or 'timestamp_utc' not in r for r in doc.metadata['referencias']):
            raise ValueError('Referências ausentes ou inválidas.')

    # [R2.6, R4.4, R4.5] Busca erros históricos, sem confirmar erro atual ou solução.
    @tool
    def buscar_erros_historicos(pergunta: str, aplicacao: str = '', ambiente: str = '', inicio_utc: str = '', fim_utc: str = '') -> dict:
        """Busca erros históricos, sem confirmar erro atual ou solução.

        Use aplicação exata (ex.: LicitaSoft.Auth). Ambiente deve corresponder
        ao valor real nos logs; vazio reúne ambientes distintos. Não infira
        ambiente histórico a partir do nome do contexto Kubernetes.
        """
        pergunta, aplicacao, ambiente = pergunta.strip(), aplicacao.strip(), ambiente.strip()
        if not pergunta:
            return {'erro': 'A pergunta não pode estar vazia.'}
        if inicio_utc or fim_utc:
            try:
                inicio = datetime.fromisoformat(inicio_utc.replace('Z','+00:00')) if inicio_utc else None
                fim = datetime.fromisoformat(fim_utc.replace('Z','+00:00')) if fim_utc else None
                if any(v and v.tzinfo is None for v in (inicio,fim)) or (inicio and fim and inicio>fim): raise ValueError()
            except ValueError:
                return {'erro':'Período inválido; use ISO8601 com fuso.','codigo':'recorte_invalido'}
        else: inicio = fim = None
        # [R2.6, R4.4, R4.5] Aplica o período solicitado à ocorrência, sem confundir ausência de timestamp com correspondência.
        def aceita_ref(r):
            if ambiente and r.get('ambiente')!=ambiente: return False
            if not inicio and not fim: return True
            try:
                t=datetime.fromisoformat(r['timestamp_utc'].replace('Z','+00:00'))
                # A origem v1 declara UTC para timestamps sem offset.
                if t.tzinfo is None: t=t.replace(tzinfo=timezone.utc)
                return (not inicio or t>=inicio) and (not fim or t<=fim)
            except (KeyError,ValueError): return False
        # Filtra referências antes do top-k e também antes da expansão.
        # [R2.6, R4.4, R4.5] Seleciona documentos pelo recorte confirmado de aplicação, ambiente e referências temporais.
        def filtro(meta):
            return (not aplicacao or meta['aplicacao'] == aplicacao) and (
                any(aceita_ref(r) for r in meta['referencias']))
        from copy import deepcopy
        docs = deepcopy(documentos)
        for d in docs: d.metadata['referencias']=[r for r in d.metadata['referencias'] if aceita_ref(r)]
        try:
            busca = buscar_mensagens(indice, pergunta, docs, filtro=filtro)
            resultados = busca['resultados']
        except Exception as erro:
            # Falha externa é explícita; nunca convertida em ausência de registros.
            return {'erro': 'Busca histórica indisponível.', 'tipo_erro': type(erro).__name__}
        retorno = recuperar_evidencias(resultados, docs, aplicacao, ambiente)
        promovidos = {r['conteudo_id'] for r in busca['ranking'] if r['criterio'] == 'mensagem_da_mesma_ocorrencia'}
        for evidencia in retorno['evidencias']:
            if evidencia['conteudo_id'] in promovidos:
                evidencia['origem_recuperacao'] = 'ranking_por_ocorrencia'
        enriquecer_referencias(retorno,catalogo)
        retorno.update(consultado_em_utc=datetime.now(timezone.utc).isoformat(),inicio_utc=inicio_utc or None,fim_utc=fim_utc or None,
                       score_significado='Distância L2 do próprio trecho; a ordem final prioriza mensagens da mesma ocorrência dos candidatos vetoriais. Não é probabilidade nem relevância calibrada.',
                       ranking_metodo=busca['versao'],ranking=busca['ranking'],
                       vetorial_top3=[dict(conteudo_id=d.metadata['conteudo_id'],distancia_l2=s) for d,s in busca['vetorial_top3']],
                       origem='SistemaLog',indice_versao=cfg.get('versao','logs_v1'))
        retorno['pergunta'] = pergunta
        return retorno
    return buscar_erros_historicos
