"""Proveniência e apresentação determinísticas, sem dependências de LLM."""
import json
import re
from collections import defaultdict
from datetime import datetime


# [R4.4, R4.5, R5.1] Compatibilidade com índice v1; não procura marcadores dentro de frases.
def extrair_mensagem_erro(texto):
    """Compatibilidade com índice v1; não procura marcadores dentro de frases."""
    texto = texto.replace('\r\n', '\n')
    inicio = re.search(r'(?m)^Mensagem:[ \t]*', texto)
    if not inicio:
        return None
    fim = re.search(
        r'(?m)^(?:Exceção|Stack trace|Caminho da requisição|Método HTTP|Status HTTP|Aplicação|Nível|Tipo de exceção):',
        texto[inicio.end():],
    )
    valor = texto[inicio.end():inicio.end() + fim.start()] if fim else texto[inicio.end():]
    return valor.strip() or None


# [R4.4, R4.5, R5.1] Distingue ocorrências por origem, aplicação, ambiente, identificador e instante.
def chave_registro(aplicacao, ref):
    # O mesmo ID em ambientes distintos não é a mesma ocorrência.
    return (ref.get('origem','SistemaLog'), aplicacao, ref.get('ambiente'), str(ref['registro_id']), ref.get('timestamp_utc'))


# [R4.4, R4.5, R5.1] Ordena referências por data e identificador para produzir exibição reproduzível.
def ordenar_referencias(refs):
    # [R4.4, R4.5, R5.1] Compõe a chave de ordenação sem tratar IDs iguais de instantes distintos como um único registro.
    def chave(ref):
        valor = str(ref.get('timestamp_utc') or '')
        try:
            data = datetime.fromisoformat(valor.replace('Z', '+00:00'))
            # Fontes do projeto declaram UTC quando não há offset.
            from datetime import timezone
            return ((data.replace(tzinfo=timezone.utc) if data.tzinfo is None else data).timestamp(), str(ref.get('registro_id')), str(ref.get('chunk_id')))
        except (ValueError, OverflowError):
            return (float('-inf'), str(ref.get('registro_id')), str(ref.get('chunk_id')))
    return sorted(refs, key=chave, reverse=True)


# [R4.4, R4.5, R5.1] Expande somente ocorrências selecionadas; não propaga referências de outro registro.
def recuperar_evidencias(resultados, documentos, aplicacao='', ambiente='', max_trechos=8,
                         max_caracteres=14000, max_referencias=5):
    """Expande somente ocorrências selecionadas; não propaga referências de outro registro."""
    por_registro = defaultdict(dict)
    for doc in documentos:
        for ref in doc.metadata['referencias']:
            por_registro[chave_registro(doc.metadata['aplicacao'], ref)][doc.metadata['conteudo_id']] = doc
    candidatos = {}
    selecionados = set()
    limitadas = False
    for doc, distancia in resultados:
        if aplicacao and doc.metadata['aplicacao'] != aplicacao:
            continue
        refs = [r for r in doc.metadata['referencias'] if not ambiente or r.get('ambiente') == ambiente]
        if not refs:
            continue
        refs = ordenar_referencias(refs)
        limitadas |= len(refs) > max_referencias
        refs = refs[:max_referencias]
        selecionados.update(chave_registro(doc.metadata['aplicacao'], r) for r in refs)
        candidatos[doc.metadata['conteudo_id']] = (doc, 'busca_semantica', float(distancia))
    # Ordenação estável; mensagens têm prioridade sobre contexto na expansão.
    relacionados = {}
    for chave in sorted(selecionados, key=str):
        relacionados.update(por_registro[chave])
    for cid, doc in sorted(relacionados.items(), key=lambda item: (extrair_mensagem_erro(item[1].page_content) is None, item[0])):
        candidatos.setdefault(cid, (doc, 'expansao_por_registro', None))
    evidencias = []
    caracteres = 0
    for cid, (doc, origem, distancia) in candidatos.items():
        if len(evidencias) >= max_trechos:
            break
        texto = doc.page_content
        if caracteres + len(texto) > max_caracteres:
            continue
        refs = ordenar_referencias([
            r for r in doc.metadata['referencias']
            if chave_registro(doc.metadata['aplicacao'], r) in selecionados
        ])
        mensagem = extrair_mensagem_erro(texto)
        evidencias.append(dict(
            conteudo_id=cid, mensagem_erro=mensagem, contem_mensagem_explicita=mensagem is not None,
            aplicacao=doc.metadata['aplicacao'], tipo_excecao=doc.metadata['tipo_excecao'],
            origem_recuperacao=origem, distancia=distancia, texto=texto,
            total_referencias=doc.metadata.get('total_referencias_recorte',len(doc.metadata['referencias'])),
            referencias_limitadas=len(refs) > max_referencias or len(refs) < doc.metadata.get('total_referencias_recorte',len(doc.metadata['referencias'])),
            referencias=refs[:max_referencias],
        ))
        caracteres += len(texto)
    return dict(aplicacao_filtrada=aplicacao or None, ambiente_filtrado=ambiente or None,
                quantidade_trechos=len(evidencias), caracteres_textuais=caracteres,
                contexto_limitado=len(evidencias) < len(candidatos),
                referencias_limitadas=limitadas or any(e['referencias_limitadas'] for e in evidencias),
                evidencias=evidencias,
                aviso='Busca por similaridade; resultados não comprovam relevância nem erro atual. '
                      'Mensagem extraída de trecho v1 pode estar incompleta. Ambiente sem filtro pode reunir ambientes distintos.')


# [R4.4, R4.5, R5.1] Valida campos exatos; não equivale a validação semântica/NLI.
def validar_citacoes(citacoes, evidencias):
    """Valida campos exatos; não equivale a validação semântica/NLI."""
    for c in citacoes:
        candidatos = [e for e in evidencias if e['conteudo_id'] == c.get('conteudo_id')
                      and e['aplicacao'] == c.get('aplicacao')
                      and e.get('mensagem_erro') == c.get('mensagem_erro')]
        if not any(all(c.get(k) == r.get(k) for k in ('registro_id', 'timestamp_utc', 'ambiente', 'chunk_id'))
                   for e in candidatos for r in e['referencias']):
            raise ValueError('Citação não corresponde à evidência recuperada.')
    return True


# [R4.4, R4.5, R5.1] Exibe exclusivamente observações das ferramentas; texto livre do agente não é publicado.
def apresentar_resultado(resultado):
    """Exibe exclusivamente observações das ferramentas; texto livre do agente não é publicado."""
    linhas = ['RELATÓRIO DE EVIDÊNCIAS', 'Estado atual e histórico são fontes distintas.']
    etapas = resultado.get('intermediate_steps', [])
    if not etapas:
        return '\n'.join(linhas + ['Nenhuma ferramenta foi executada; não há evidências consultadas.'])
    for acao, obs in etapas:
        linhas.extend(['', f'Fonte: {acao.tool}'])
        if not isinstance(obs, dict):
            linhas.append('Retorno inválido: evidência não apresentada.')
            continue
        if acao.tool != 'buscar_erros_historicos' or 'erro' in obs:
            linhas.append(json.dumps(obs, ensure_ascii=False, indent=2))
            continue
        linhas.append(json.dumps({k:v for k,v in obs.items() if k != 'evidencias'}, ensure_ascii=False, indent=2))
        for e in obs.get('evidencias', []):
            linhas.extend(['', 'Candidato recuperado; similaridade não confirma relevância à pergunta.', f"Conteúdo: {e['conteudo_id']}", f"Aplicação: {e['aplicacao']}",
                           f"Mensagem: {e['mensagem_erro']}" if e.get('mensagem_erro') else 'Contexto técnico (sem mensagem explícita).'])
            for r in e['referencias']:
                c = dict(conteudo_id=e['conteudo_id'], aplicacao=e['aplicacao'], mensagem_erro=e.get('mensagem_erro'), **r)
                validar_citacoes([c], [e])
                linhas.append(json.dumps(r, ensure_ascii=False))
            if e.get('referencias_limitadas',False):
                linhas.append('Referências omitidas; este retorno não representa todas as ocorrências.')
    linhas.extend(['', 'Limites: consulta de pods não comprova saúde completa; ausência no SQLite não comprova ausência de problemas.',
                   'O rascunho livre do modelo não é uma resposta validada e não integra este relatório.'])
    return '\n'.join(linhas)
