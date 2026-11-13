"""Métricas sem gabarito para consultas reais; não medem acurácia semântica global."""
import math

from kubeinsight.validacao.analise import _selo

VERSAO = 'online-v1'
FERRAMENTAS = {'pods': 'consultar_pods', 'metricas': 'consultar_metricas',
               'historico': 'buscar_erros_historicos', 'investigacoes': 'consultar_investigacoes',
               'diagnostico': 'investigar_pods'}


def _metrica(n, denominador, descricao, motivo='Sem observações aplicáveis.'):
    return dict(score=n / denominador if denominador else None, n=n, denominador=denominador,
                descricao=descricao, motivo=None if denominador else motivo)


def _argumentos_no_escopo(chamada, escopo, geral):
    argumentos = chamada.get('argumentos') or {}
    ferramenta = chamada.get('ferramenta')
    if ferramenta not in FERRAMENTAS.values():
        return False
    if geral:
        correto = ferramenta == 'investigar_pods' and argumentos.get('servico') in escopo.get('servicos', [])
    elif ferramenta == 'buscar_erros_historicos':
        correto = bool(escopo.get('aplicacao') and escopo.get('ambiente')) and (
            argumentos.get('aplicacao') == escopo['aplicacao'] and
            argumentos.get('ambiente') == escopo['ambiente'])
    else:
        correto = bool(escopo.get('servico')) and argumentos.get('servico') == escopo['servico']
    if ferramenta == 'investigar_pods':
        correto = correto and argumentos.get('pod', '') == escopo.get('pod', '')
        correto = correto and all(not escopo.get(campo) or argumentos.get(campo) == escopo[campo]
                                  for campo in ('inicio_utc', 'fim_utc'))
    return bool(correto)


def _citacao_integra(afirmacao):
    try:
        fonte = afirmacao['fonte']
        return (fonte['integridade'] == _selo(fonte) and fonte['fonte_id'] == afirmacao['fonte_id']
                and fonte['campos'][afirmacao['campo_id']]['texto'] == afirmacao['texto'])
    except (KeyError, TypeError, ValueError):
        return False


def _escores_validos(escores):
    return (isinstance(escores, dict) and set(escores) == {'entailment', 'neutral', 'contradiction'}
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                    and 0 <= v <= 1 for v in escores.values())
            and abs(sum(escores.values()) - 1) < .01)


def avaliar_consulta(resultado):
    """Compara execução e plano resolvido; ausência de NLI/citações fica não aplicável."""
    trajetoria = resultado.get('trajetoria') or []
    escopo = resultado.get('escopo') or {}
    geral = resultado.get('tipo_consulta') == 'geral'
    esclarecimento = resultado.get('status') == 'esclarecimento'
    if esclarecimento:
        esperadas = set()
    elif geral:
        esperadas = {('investigar_pods', servico) for servico in escopo.get('servicos', [])}
    else:
        esperadas = {(FERRAMENTAS[intencao], escopo.get('servico'))
                     for intencao in escopo.get('intencoes', []) if intencao in FERRAMENTAS}
    corretas = [_argumentos_no_escopo(t, escopo, geral) for t in trajetoria]
    concluidas = {(t['ferramenta'], escopo.get('servico') if t['ferramenta'] == 'buscar_erros_historicos'
                  else t.get('argumentos', {}).get('servico'))
                 for t, correta in zip(trajetoria, corretas) if correta and t.get('status') == 'ok'}
    no_plano = sum(correta and (t['ferramenta'], escopo.get('servico') if t['ferramenta'] == 'buscar_erros_historicos'
                    else t.get('argumentos', {}).get('servico')) in esperadas
                   for t, correta in zip(trajetoria, corretas))
    validacao = resultado.get('validacao') or {}
    aprovadas = validacao.get('afirmacoes_com_suporte_estimado') or []
    candidatas = aprovadas + (validacao.get('afirmacoes_bloqueadas') or [])
    escores = [a['escores']['entailment'] for a in candidatas if _escores_validos(a.get('escores'))]
    motivo = 'Pedido de esclarecimento; não há consultas planejadas.' if esclarecimento else 'Não há plano de ferramentas disponível.'
    return {
        'resposta_presente': _metrica(int(bool(str(resultado.get('resposta') or '').strip())), 1,
                                     'A resposta contém texto; não avalia sua correção.'),
        'cobertura_consultas_planejadas': _metrica(len(esperadas & concluidas), len(esperadas),
            'Fração das consultas do plano resolvido concluídas com argumentos no escopo; não valida a interpretação da pergunta.', motivo),
        'argumentos_no_escopo': _metrica(sum(corretas), len(trajetoria),
            'Coerência dos argumentos com o escopo resolvido, incluindo aplicação/ambiente histórico e período de diagnóstico.'),
        'ferramentas_no_plano': _metrica(no_plano, len(trajetoria),
            'Fração das chamadas previstas no plano resolvido e com argumentos no escopo; detecta ferramentas extras.'),
        'sucesso_ferramentas': _metrica(sum(t.get('status') == 'ok' for t in trajetoria), len(trajetoria),
            'Fração das chamadas com status ok; leituras parciais não contam como completas.'),
        'integridade_citacoes': _metrica(sum(_citacao_integra(a) for a in aprovadas), len(aprovadas),
            'Confere selo da fonte, identificação do campo e texto citado; não julga relevância.'),
        'suporte_nli_medio': _metrica(sum(escores), len(escores),
            'Média de entailment dos candidatos com escores NLI válidos, incluindo bloqueados; não é acurácia.',
            'Não há escores NLI válidos nesta consulta.'),
    }
