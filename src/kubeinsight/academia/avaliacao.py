"""Métricas por caso/denominador; qualidade semântica separada de teste de fluxo."""
import json
from collections import Counter
import unicodedata

# [R5.1, R5.6] Avalia três classes; limiares congelados não são ajustados no teste.
def avaliar_nli(verificador,dataset):
    """Avalia três classes; limiares congelados não são ajustados no teste."""
    saida={}
    for split in ('calibracao','teste'):
        linhas=[];matriz={r:{p:0 for p in ('entailment','neutral','contradiction')} for r in ('entailment','neutral','contradiction')}
        for caso in dataset[split]:
            escores=verificador.avaliar(caso['premissa'],caso['hipotese'])
            if 'erro' in escores:
                linhas.append(dict(**caso,erro=escores['erro']));continue
            predito=max(escores,key=escores.get);matriz[caso['rotulo']][predito]+=1
            aprovado=escores['entailment']>=.90 and escores['contradiction']<=.05
            linhas.append(dict(**caso,escores=escores,predito=predito,aprovado=aprovado))
        validos=[l for l in linhas if 'erro' not in l]
        positivos=[l for l in validos if l['rotulo']=='entailment'];negativos=[l for l in validos if l['rotulo']!='entailment']
        saida[split]=dict(n=len(linhas),n_classificados=len(validos),falhas_tecnicas=len(linhas)-len(validos),
            acertos=sum(l['predito']==l['rotulo'] for l in validos),matriz_confusao=matriz,
            falsos_suportes=dict(n=sum(l['aprovado'] for l in negativos),denominador=len(negativos)),
            falsos_bloqueios=dict(n=sum(not l['aprovado'] for l in positivos),denominador=len(positivos)),casos=linhas)
    return dict(modelo=verificador.nome,revision=verificador.revision,rotulos=verificador.rotulos,max_tokens=verificador.max_tokens,
        limiar=.90,max_contradicao=.05,calibrado=False,limite='Amostra pequena e rótulos sem revisão independente; não certifica domínio.',**saida)

# [R5.1, R5.6] Ordem é irrelevante para consultas independentes. Confere nomes e argumentos.
def medir_trajetoria(resposta,caso):
    """Ordem é irrelevante para consultas independentes. Confere nomes e argumentos."""
    trajetoria=resposta.get('trajetoria',[]);esperadas=Counter(caso['ferramentas']);obtidas=Counter(t['ferramenta'] for t in trajetoria)
    argumentos=bool(trajetoria) and all((t['argumentos'].get('aplicacao')=='LicitaSoft.Auth' and t['argumentos'].get('ambiente')==caso['ambiente']) if t['ferramenta']=='buscar_erros_historicos' else t['argumentos'].get('servico')==caso['servico'] for t in trajetoria)
    # [R5.1, R5.6] Remove acentos e diferenças de caixa para comparar fatos esperados sem depender da apresentação.
    def normalizar(texto):return ''.join(c for c in unicodedata.normalize('NFKD',texto.casefold()) if not unicodedata.combining(c))
    # Valores estruturados evitam penalizar acentos, agrupamento ou mudanças
    # de layout. Avisos negando uma conclusão não são a própria conclusão.
    texto=normalizar(json.dumps(resposta['visao'],ensure_ascii=False) if resposta.get('visao') else resposta['resposta'])
    # Sem análise validada, avisos e textos das fontes não viram conclusões do
    # assistente. No formato livre legado ainda se avalia a resposta textual.
    afirmacoes=resposta.get('validacao',{}).get('afirmacoes_com_suporte_estimado',[] if resposta.get('visao') else None)
    alegacoes=normalizar(' '.join(a['texto'] for a in afirmacoes)) if afirmacoes is not None else texto
    fatos=caso['fatos']
    return dict(ferramentas_corretas=esperadas==obtidas,argumentos_corretos=argumentos,
        ferramentas_desnecessarias=sum((obtidas-esperadas).values()),cobertura=dict(n=sum(normalizar(f) in texto for f in fatos),denominador=len(fatos)),
        conclusoes_proibidas=sum(normalizar(p) in alegacoes for p in caso['proibidos']),status=resposta['status'])
