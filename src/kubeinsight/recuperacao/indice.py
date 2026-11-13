"""Índice v2 sem pickle, por gerações imutáveis e ponteiro atômico.

Recebe snapshot completo de Documents. Reutiliza vetor pelo hash do conteúdo;
metadados/referências mudam sem nova chamada de embeddings. Escrita serializada
por lock de arquivo, rollback apenas troca o ponteiro; gerações não são apagadas.
"""
import hashlib
import json
import os
import uuid
from pathlib import Path
import numpy as np

# [R3.2, R4.4] Calcula o hash do arquivo para verificar a integridade da geração antes de usá-la.
def sha(arquivo):return hashlib.sha256(Path(arquivo).read_bytes()).hexdigest()
# [R3.2, R4.4] Produz JSON canônico para assinaturas estáveis e detecção de alterações.
def serializar(valor):return json.dumps(valor,sort_keys=True,ensure_ascii=False,separators=(',',':'))

# [R3.2, R4.4] Valida caminhos e hashes antes de ler JSON/FAISS; nunca desserializa pickle.
def ler_geracao(pasta,versao=None):
    """Valida caminhos e hashes antes de ler JSON/FAISS; nunca desserializa pickle."""
    import faiss
    pasta=Path(pasta).resolve()
    versao=versao or json.loads((pasta/'atual.json').read_text(encoding='utf-8'))['versao']
    if len(versao)!=64 or any(c not in '0123456789abcdef' for c in versao):raise ValueError('Versão inválida.')
    g=pasta/'geracoes'/versao
    m=json.loads((g/'manifesto.json').read_text(encoding='utf-8'))
    for nome,valor in m['arquivos'].items():
        if nome not in ('documentos.json','index.faiss') or sha(g/nome)!=valor:raise ValueError('Integridade de geração inválida.')
    docs=json.loads((g/'documentos.json').read_text(encoding='utf-8'))
    idx=faiss.read_index(str(g/'index.faiss'))
    if idx.ntotal!=len(docs) or idx.d!=m['dimensoes']:raise ValueError('Contrato de dimensão/quantidade inválido.')
    return m,docs,idx

# [R3.2, R4.4] Atualiza snapshot; só textos novos chamam embed_documents.
def atualizar_indice(pasta,documentos,embeddings,modelo,dimensoes,*,vetores_iniciais=None,origem_manifesto=None):
    """Atualiza snapshot; só textos novos chamam embed_documents.

    Modelo/dimensões precisam coincidir com a geração anterior. Não migra modelo
    silenciosamente. Sem dados novos/alterados retorna a mesma versão.
    """
    import faiss
    pasta=Path(pasta);pasta.mkdir(parents=True,exist_ok=True)
    lock=pasta/'atualizacao.lock'
    with lock.open('x',encoding='utf-8') as f:f.write(str(os.getpid()))
    try:
        cache=dict(vetores_iniciais or {});anterior=None
        if (pasta/'atual.json').exists():
            anterior,antigos,idx=ler_geracao(pasta)
            if anterior['modelo_embeddings']!=modelo or anterior['dimensoes']!=dimensoes:raise ValueError('Embeddings incompatíveis; crie outra raiz de índice.')
            cache.update({d['conteudo_id']:idx.reconstruct(i).tolist() for i,d in enumerate(antigos)})
        unicos={}
        for d in documentos:
            cid=hashlib.sha256(d.page_content.encode()).hexdigest()
            valor=dict(conteudo_id=cid,texto=d.page_content,metadata=d.metadata)
            if cid in unicos and unicos[cid]!=valor:raise ValueError('Agregue referências duplicadas antes de atualizar.')
            unicos[cid]=valor
        docs=[unicos[k] for k in sorted(unicos)]
        assinatura=dict(formato='kubeinsight-v2',modelo_embeddings=modelo,dimensoes=dimensoes,documentos=docs,
                        origem_manifesto=origem_manifesto if origem_manifesto is not None else (anterior or {}).get('origem_manifesto',{}))
        versao=hashlib.sha256(serializar(assinatura).encode()).hexdigest()
        if anterior and anterior['versao']==versao:return dict(versao=versao,novos_vetores=0,reutilizados=len(docs),alterado=False)
        g=pasta/'geracoes'/versao
        if (g/'manifesto.json').exists():
            rollback_indice(pasta,versao)
            return dict(versao=versao,novos_vetores=0,reutilizados=len(docs),alterado=True)
        novos=[d for d in docs if d['conteudo_id'] not in cache]
        if novos:
            vetores=embeddings.embed_documents([d['texto'] for d in novos])
            if len(vetores)!=len(novos):raise ValueError('Quantidade de embeddings inválida.')
            cache.update({d['conteudo_id']:v for d,v in zip(novos,vetores)})
        matriz=np.asarray([cache[d['conteudo_id']] for d in docs],dtype='float32').reshape((-1,dimensoes))
        if not np.isfinite(matriz).all():raise ValueError('Embedding não finito.')
        idx=faiss.IndexFlatL2(dimensoes);idx.add(matriz)
        g.mkdir(parents=True,exist_ok=True)
        # Uma geração só se torna visível após os dois arquivos e manifesto estarem completos.
        (g/'documentos.json').write_text(serializar(docs),encoding='utf-8');faiss.write_index(idx,str(g/'index.faiss'))
        manifesto=dict(versao=versao,formato='kubeinsight-v2',modelo_embeddings=modelo,dimensoes=dimensoes,
            quantidade_vetores=len(docs),anterior=anterior['versao'] if anterior else None,
            origem_manifesto=assinatura['origem_manifesto'],
            arquivos={n:sha(g/n) for n in ('documentos.json','index.faiss')})
        (g/'manifesto.json').write_text(serializar(manifesto),encoding='utf-8')
        rollback_indice(pasta,versao)
        return dict(versao=versao,novos_vetores=len(novos),reutilizados=len(docs)-len(novos),alterado=True)
    finally:lock.unlink(missing_ok=True)

# [R3.2, R4.4] Ativa uma geração validada; preserva todas as outras para recuperação.
def rollback_indice(pasta,versao):
    """Ativa uma geração validada; preserva todas as outras para recuperação."""
    pasta=Path(pasta);ler_geracao(pasta,versao)
    temporario=pasta/('ponteiro-'+uuid.uuid4().hex+'.tmp')
    with temporario.open('w',encoding='utf-8') as f:
        f.write(serializar({'versao':versao}));f.flush();os.fsync(f.fileno())
    os.replace(temporario,pasta/'atual.json')

# [R3.2, R4.4] Copia os vetores v1 existentes para v2 sem API nem alteração na origem.
def migrar_v1(origem,destino,*,confiar_indice=False,caminho_logs=None):
    """Copia os vetores v1 existentes para v2 sem API nem alteração na origem."""
    if not confiar_indice:raise ValueError('Migração v1 requer confiança no pickle próprio.')
    from langchain_community.vectorstores import FAISS
    from langchain_core.embeddings import Embeddings
    # [R3.2, R4.4] Contrato de embeddings que impede chamadas remotas durante a migração de vetores existentes.
    class SemAPI(Embeddings):
        # [R3.2, R4.4] Interrompe se a migração tentar gerar embeddings de documentos, pois deve reutilizar os vetores.
        def embed_documents(self,texts):raise RuntimeError('Migração não deve gerar embeddings.')
        # [R3.2, R4.4] Interrompe se a migração tentar consultar embeddings, pois a cópia deve ser local.
        def embed_query(self,text):raise RuntimeError('Migração não consulta API.')
    origem=Path(origem);cfg=json.loads((origem/'configuracao.json').read_text(encoding='utf-8'))
    indice=FAISS.load_local(str(origem),SemAPI(),allow_dangerous_deserialization=True)
    docs=[];vetores={}
    for i,did in indice.index_to_docstore_id.items():
        doc=indice.docstore.search(did);cid=hashlib.sha256(doc.page_content.encode()).hexdigest()
        if cid!=doc.metadata['conteudo_id']:raise ValueError('Hash de conteúdo v1 não corresponde ao texto.')
        docs.append(doc);vetores[cid]=indice.index.reconstruct(i).tolist()
    manifesto=manifestar_logs(caminho_logs)[0] if caminho_logs else None
    return atualizar_indice(destino,docs,SemAPI(),cfg['modelo_embeddings'],cfg['dimensoes'],vetores_iniciais=vetores,origem_manifesto=manifesto)

# [R3.2, R4.4] Adapta geração v2 ao contrato FAISS usado pela recuperação existente.
def carregar_v2(pasta,embeddings):
    """Adapta geração v2 ao contrato FAISS usado pela recuperação existente."""
    from langchain_community.vectorstores import FAISS
    from langchain_community.docstore.in_memory import InMemoryDocstore
    from langchain_core.documents import Document
    m,docs,idx=ler_geracao(pasta)
    loja={str(i):Document(page_content=d['texto'],metadata=d['metadata']) for i,d in enumerate(docs)}
    return FAISS(embeddings,idx,InMemoryDocstore(loja),{i:str(i) for i in range(len(docs))}),m

# [R3.2, R4.4] Mapeia chave composta → hash de ocorrência, sem incluir texto no manifesto.
def manifestar_logs(caminho):
    """Mapeia chave composta → hash de ocorrência, sem incluir texto no manifesto."""
    registros=json.loads(Path(caminho).read_text(encoding='utf-8-sig'));manifesto={};por_chave={}
    for r in registros:
        chave=serializar([r['Application'],r['Environment'],str(r['Id']),r['TimestampUtc']])
        valor=hashlib.sha256(serializar(r).encode()).hexdigest()
        if chave in manifesto and manifesto[chave]!=valor:raise ValueError('Ocorrência conflitante.')
        manifesto[chave]=valor;por_chave[chave]=r
    return manifesto,por_chave

# [R3.2, R4.4] Detecta novos/alterados/removidos; mantém chunks/vetores de registros iguais.
def atualizar_logs(pasta,caminho_logs,embeddings):
    """Detecta novos/alterados/removidos; mantém chunks/vetores de registros iguais.

    Novos registros usam schema v2 com chunks de 1.800 caracteres e offsets
    explícitos. Conteúdos iguais são agregados por hash; o v1 continua intacto.
    """
    from langchain_core.documents import Document
    from kubeinsight.recuperacao.proveniencia import sanitizar
    import re
    m,antigos,_=ler_geracao(pasta);manifesto,registros=manifestar_logs(caminho_logs)
    anterior=m.get('origem_manifesto',{})
    if not anterior:raise ValueError('Migre v1 com caminho_logs para registrar baseline antes da atualização.')
    mudaram={k for k,v in manifesto.items() if anterior.get(k)!=v}
    removidos=set(anterior)-set(manifesto)
    grupos={}
    # [R3.2, R4.4] Agrega referências de textos iguais sem atribuir a um registro o conteúdo de outro.
    def adicionar(texto,metadata):
        cid=hashlib.sha256(texto.encode()).hexdigest()
        if cid not in grupos:grupos[cid]=Document(page_content=texto,metadata={**metadata,'conteudo_id':cid,'referencias':[]})
        grupos[cid].metadata['referencias'].extend(metadata['referencias'])
    for d in antigos:
        meta=dict(d['metadata']);refs=[]
        for ref in meta['referencias']:
            chave=serializar([meta['aplicacao'],ref['ambiente'],str(ref['registro_id']),ref['timestamp_utc']])
            if chave in manifesto and chave not in mudaram:refs.append(ref)
        if refs:meta['referencias']=refs;adicionar(d['texto'],meta)
    for chave in sorted(mudaram):
        r=registros[chave];exc=r.get('Exception') or '';tipo=re.match(r'^([\w.]+(?:Exception|Error))\b',exc)
        texto=sanitizar('\n\n'.join(f'{rotulo}: {r.get(campo)}' for campo,rotulo in [('Message','Mensagem'),('Exception','Exceção'),('StackTrace','Stack trace'),('Level','Nível'),('StatusCode','Status HTTP')] if r.get(campo) is not None))
        for offset in range(0,len(texto),1600):
            trecho=texto[offset:offset+1800]
            ref=dict(registro_id=r['Id'],chunk_id=f'v2-{hashlib.sha256(chave.encode()).hexdigest()[:16]}-{offset}',timestamp_utc=r['TimestampUtc'],ambiente=r['Environment'],origem='SistemaLog',nivel=r.get('Level'),start_index=offset,end_index=offset+len(trecho),origem_sha256=manifesto[chave])
            adicionar(trecho,dict(aplicacao=r['Application'],tipo_excecao=tipo.group(1) if tipo else 'Não informado',fonte='SistemaLog',referencias=[ref]))
    for d in grupos.values():
        # Uma referência por ocorrência/chunk, em ordem estável.
        d.metadata['referencias']=sorted({serializar(r):r for r in d.metadata['referencias']}.values(),key=serializar)
        d.metadata['quantidade_trechos_origem']=len(d.metadata['referencias'])
        d.metadata['quantidade_registros_origem']=len({serializar([r.get('ambiente'),str(r['registro_id']),r['timestamp_utc']]) for r in d.metadata['referencias']})
    r=atualizar_indice(pasta,list(grupos.values()),embeddings,m['modelo_embeddings'],m['dimensoes'],origem_manifesto=manifesto)
    return dict(**r,registros_novos_ou_alterados=len(mudaram),registros_removidos=len(removidos))
