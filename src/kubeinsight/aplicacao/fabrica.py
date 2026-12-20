"""Composição das dependências da conversa conforme o modo demo ou real."""
import os
from langchain_core.tools import StructuredTool
from kubeinsight.validacao.analise import VerificadorNLI

# [R2.4, R4.2, R5.2] Inicializa conexões por modo. NLI indisponível bloqueia só a síntese.
def criar_conversa(config,*,usar_nli=True):
    """Inicializa conexões por modo. NLI indisponível bloqueia só a síntese."""
    from kubeinsight.aplicacao.integrador import Conversa

    config.validar()
    if config.modo=='real':
        if not os.getenv('OPENAI_API_KEY'): raise ValueError('Configure OPENAI_API_KEY localmente')
        from langchain_openai import ChatOpenAI
        from kubeinsight.ferramentas.kubernetes import criar_ferramentas_kubernetes
        from kubeinsight.ferramentas.rag import criar_ferramenta_rag
        from kubeinsight.ferramentas.investigacoes import criar_ferramenta_investigacoes
        modelo=ChatOpenAI(model=config.modelo,temperature=0,timeout=config.timeout,max_retries=0,max_tokens=config.max_output_tokens)
        from kubeinsight.academia.demo import criar_ferramentas_demo
        contratos={f.name:f for f in criar_ferramentas_demo()}
        # [R2.4, R4.2, R5.2] Mantém o contrato da ferramenta quando a dependência falha, sem fabricar dados ou retorno vazio.
        def indisponiveis(nomes,erro):
            tipo=type(erro).__name__
            # [R2.4, R4.2, R5.2] Devolve um erro tipado de inicialização para o executor registrar a fonte indisponível.
            def falha(**kwargs):return dict(erro='Dependência indisponível na inicialização.',codigo='dependencia_indisponivel',tipo_erro=tipo)
            return [StructuredTool.from_function(falha,name=nome,description=contratos[nome].description.replace('DUMMY','configurada'),args_schema=contratos[nome].args_schema) for nome in nomes]
        ferramentas=[]
        try:ferramentas.extend(criar_ferramentas_kubernetes(config.contexto,config.namespace,timeout=config.timeout))
        except Exception as erro:ferramentas.extend(indisponiveis(['consultar_pods','consultar_metricas','investigar_pods'],erro))
        try:
            if os.getenv("KUBEINSIGHT_VECTOR_STORE", "faiss") == "pgvector":
                from langchain_openai import OpenAIEmbeddings
                from kubeinsight.persistencia.pgvector import criar_ferramenta_pgvector
                modelo_vetor = os.environ["KUBEINSIGHT_EMBEDDING_MODEL"]
                ferramentas.append(criar_ferramenta_pgvector(
                    os.environ["KUBEINSIGHT_PG_GENERATION"], modelo_vetor,
                    OpenAIEmbeddings(model=modelo_vetor, request_timeout=config.timeout, max_retries=0)))
            else:
                ferramentas.append(criar_ferramenta_rag(config.raiz/config.indice,confiar_indice=config.confiar_indice,caminho_origem=config.raiz/'data/raw/logs_erros.json'))
        except Exception as erro:ferramentas.extend(indisponiveis(['buscar_erros_historicos'],erro))
        try:ferramentas.append(criar_ferramenta_investigacoes(config.raiz/'data/kubeinsight.db'))
        except Exception as erro:ferramentas.extend(indisponiveis(['consultar_investigacoes'],erro))
        sintese=modelo
    else:
        from kubeinsight.academia.demo import ModeloDemo,criar_ferramentas_demo
        modelo=ModeloDemo();ferramentas=criar_ferramentas_demo();sintese=None
    verificador=None
    if usar_nli:
        try:verificador=VerificadorNLI(revision=config.revision_nli,local_files_only=config.nli_local)
        except (OSError,ValueError,ImportError): pass  # A análise retorna nli_indisponivel, fatos diretos continuam visíveis.
    return Conversa(config,ferramentas,modelo,verificador,sintese)
