"""Resumo de leitura rápida, sem alterar fatos, validação ou resultados técnicos."""
import re
import math
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from kubeinsight.dominio.sinais_logs import sinais_do_pod


# [R5.5] Apresenta nomes conhecidos com linguagem legível, mantendo a identidade interna do serviço.
def nome_servico(servico):
    nomes = {'auth': 'Autenticação', 'pesquisa-preco': 'Pesquisa de preço',
             'worker-pesquisa-preco': 'Processamento de pesquisa de preço',
             'worker-email': 'E-mails', 'worker-log': 'Processamento de registros',
             'pagamento': 'Pagamentos', 'relatorio': 'Relatórios', 'rabbitmq': 'Fila de mensagens'}
    return nomes.get(servico, str(servico or 'serviço').replace('-', ' ').capitalize())


# [R5.1, R5.5] Mostra o instante de origem em Brasília; ausência de horário continua explícita.
def horario_amigavel(valor):
    if not valor:
        return 'horário não informado'
    try:
        data = datetime.fromisoformat(str(valor).replace('Z', '+00:00'))
        if data.tzinfo is None:
            data = data.replace(tzinfo=timezone.utc)
        return data.astimezone(ZoneInfo('America/Sao_Paulo')).strftime('%d/%m/%Y às %H:%M')
    except (ValueError, TypeError):
        return 'horário não reconhecido'


# [R5.1, R5.5] Traduz somente padrões explícitos dos registros, sem inferir uma causa ou disponibilidade atual.
def descrever_registro(texto):
    if 'ExternalServiceException:' in texto and 'PNCP' in texto and 'indispon' in texto.casefold():
        return 'O registro informa que o PNCP estava temporariamente indisponível durante a consulta.'
    if re.search(r'\b(?:StatusCode:\s*|responded\s+)502\b',texto,re.I):
        return 'A API registrou uma solicitação que terminou com erro HTTP 502.'
    if 'BrokerUnreachableException' in texto:
        return 'A aplicação registrou tentativas sem sucesso de conexão com a fila de mensagens (RabbitMQ).'
    if 'SocketException' in texto or 'ConnectFailureException' in texto:
        return 'Foi registrado um problema de conexão.'
    if 'TimeoutException' in texto:
        return 'Foi registrada uma operação que ultrapassou o tempo de espera.'
    if 'UnauthorizedAccessException' in texto or 'AuthenticationException' in texto:
        return 'Foi registrado um problema de acesso ou autenticação.'
    return 'O serviço registrou uma mensagem de erro. A mensagem original está nos detalhes.'


# [R3.5, R5.5] Explica esclarecimentos comuns em linguagem de uso, sem mudar a decisão de consultar ou interromper.
def mensagem_amigavel(resultado):
    texto = resultado.get('resposta', '')
    if 'não tem aplicação histórica mapeada' in texto:
        servico = nome_servico(resultado.get('escopo', {}).get('servico'))
        return f'Ainda não há uma base de registros antigos associada a {servico}. Posso verificar como o serviço está agora e consultar os registros que ele ainda mantém. Peça: “Investigue esse serviço”.'
    if texto.startswith('Informe o serviço cadastrado'):
        return 'Diga qual serviço você quer verificar. Por exemplo: “Investigue o pod api hoje”.'
    return texto


# [R5.1, R5.5] Evita transformar consumo positivo muito pequeno em zero ou em porcentagem de capacidade desconhecida.
def formatar_processador(milicores):
    if isinstance(milicores, bool) or not isinstance(milicores, (int, float)) or not math.isfinite(milicores) or milicores < 0:
        return 'Não informado'
    if 0 < milicores < 10:
        return '< 0,01 núcleo'
    nucleos = milicores / 1000
    unidade = 'núcleo' if nucleos <= 1 else 'núcleos'
    return f'{nucleos:.2f}'.replace('.', ',') + ' ' + unidade


# [R5.1, R5.5] Explica um grupo histórico sem substituir a mensagem original nem generalizar a causa de uma ocorrência.
def resumir_mensagem_historica(grupo):
    mensagem = grupo['mensagem']
    codigo = grupo.get('status_http')
    nivel = str(grupo.get('nivel') or '').casefold()
    falha = isinstance(codigo, int) and codigo >= 500 or nivel in ('error', 'fatal', 'critical')
    descricao = mensagem
    if re.search(r'invalid salt.*(?:null|empty)', mensagem, re.I):
        descricao = 'Um parâmetro de segurança obrigatório estava vazio ou ausente.'
    elif mensagem == 'Erro ao criar checkout junto ao serviço de pagamento.':
        descricao = 'Não foi possível iniciar o pagamento.'
    regra = not falha and (
        re.search(r'n[ãa]o [ée] permitido|s[óo] [ée] permitido|senha inv[áa]lida|e-mail n[ãa]o cadastrado', mensagem, re.I)
        or codigo in (400, 422))
    exemplo = grupo.get('ocorrencias', [])[:1]
    detalhe_exemplo = None
    if exemplo:
        detalhe = exemplo[0].get('detalhes_origem') or {}
        if 'The checkout payment method is not available for this account.' in detalhe.get('excecao', ''):
            detalhe_exemplo = 'Nesse exemplo, o provedor de pagamento informou que essa forma de pagamento não estava disponível para a conta.'
    return dict(descricao=descricao, mensagem_original=mensagem, falha=falha,
                categoria='Falha registrada' if falha else 'Solicitação recusada pelo serviço' if regra else 'Registro anterior',
                horario=horario_amigavel(exemplo[0].get('timestamp_utc')) if exemplo else None,
                detalhe_exemplo=detalhe_exemplo)


# [R5.1, R5.5] Identifica a parte que falhou com base no erro observado, sem atribuir permissões ou causas não registradas.
def explicar_pendencias(visao, resultado):
    pendencias = []
    for erro in visao.get('erros', []):
        fonte = str(erro.get('fonte') or '').casefold()
        if 'evento' in fonte:
            parte = 'os avisos do serviço'
        elif 'logs anteriores' in fonte:
            parte = 'os registros da execução anterior'
        elif 'log' in fonte:
            parte = 'os registros do serviço'
        elif 'métrica' in fonte or 'cpu' in fonte:
            parte = 'o uso de processador e memória'
        elif 'histórico' in fonte:
            parte = 'os registros anteriores'
        elif 'investiga' in fonte and 'pod' in fonte:
            parte = 'a investigação do serviço'
        elif 'investiga' in fonte:
            parte = 'as investigações salvas'
        elif 'pod' in fonte:
            parte = 'o estado ou a identificação do serviço'
        else:
            parte = 'uma das fontes de informação'
        mensagem = str(erro.get('mensagem') or '')
        if '403' in mensagem or 'acesso negado' in mensagem.casefold():
            texto = 'Não houve autorização para consultar ' + parte + '.'
        else:
            texto = 'Não foi possível consultar ' + parte + '.'
        pendencias.append(texto)
    if not pendencias and resultado.get('consultas_faltantes'):
        nomes = {'consultar_pods': 'o estado do serviço', 'consultar_metricas': 'o uso de recursos',
                 'buscar_erros_historicos': 'os registros anteriores', 'consultar_investigacoes': 'as investigações salvas',
                 'investigar_pods': 'a investigação do serviço'}
        pendencias = ['Não foi possível concluir '+nomes.get(n, 'uma das consultas solicitadas')+'.'
                      for n in resultado['consultas_faltantes']]
    return list(dict.fromkeys(pendencias))


# [R5.1, R5.5] Resume a visão já construída e mantém separados o estado atual, registros anteriores e falhas de consulta.
def construir_resumo_usuario(resultado):
    v = resultado['visao']
    resumo = dict(servico=nome_servico(v.get('escopo', {}).get('servico')),
                  situacao='Consulta concluída', observacoes=[], achados=[], periodo=None,
                  metricas=[], historico=v.get('historico', []), registros=v.get('investigacoes', []),
                  historico_resumido=[], estado_servico=None, pendencias=explicar_pendencias(v, resultado),
                  avisos=[], modo=v.get('modo'), horario=None,
                  incompleto=bool(v.get('erros') or resultado.get('consultas_faltantes')))
    ps = v.get('pods', [])
    if v.get('pods_consultados'):
        if not ps:
            resumo['situacao'] = 'Nenhuma instância encontrada'
            resumo['observacoes'].append('Não encontrei instâncias desse serviço no local consultado.')
        else:
            executando = sum(p.get('fase') == 'Running' for p in ps)
            prontos = sum(p.get('pod_ready') is True for p in ps)
            if executando == len(ps) and prontos == len(ps):
                resumo['situacao'] = 'Em execução na consulta'
            elif any(p.get('pod_ready') is False for p in ps):
                resumo['situacao'] = 'O estado consultado precisa de atenção'
            else:
                resumo['situacao'] = 'Estado atual consultado'
            resumo['observacoes'].append(f'Cópias do serviço em execução: {executando} de {len(ps)}. Prontas para receber solicitações, segundo o ambiente: {prontos} de {len(ps)}.')
            reinicios = [p.get('reinicializacoes') for p in ps]
            if all(isinstance(n, int) for n in reinicios):
                total = sum(reinicios)
                resumo['observacoes'].append(f'{total} reinício(s) registrado(s) nas cópias consultadas.' if total else 'Nenhum reinício registrado nas cópias consultadas.')
            resumo['avisos'].append('Estar em execução não confirma que todas as operações da aplicação estejam funcionando.')
        resumo['estado_servico'] = resumo['situacao']
    for consulta in v.get('consultas', []):
        if consulta.get('consultado_em_utc'):
            resumo['horario'] = horario_amigavel(consulta['consultado_em_utc'])
            break
    grupos = {}
    for obs in v.get('diagnosticos', []):
        periodo = obs.get('janela_logs') or {}
        if periodo.get('inicio_local'):
            resumo['periodo'] = 'Registros desde ' + horario_amigavel(periodo['inicio_local'])
            if periodo.get('fim_local'):
                resumo['periodo'] += ' até ' + horario_amigavel(periodo['fim_local'])
            if periodo.get('fim_limitado_a_coleta'):
                resumo['periodo'] += ' (até o momento da consulta)'
        atuais = [l for p in obs.get('pods', []) for l in p.get('logs', []) if not l.get('anterior')]
        varreduras = [l for p in obs.get('pods', []) for l in p.get('logs', []) if l.get('varredura')]
        if varreduras:
            analisadas = sum(l.get('linhas_no_periodo', 0) for l in varreduras)
            resumo['observacoes'].append(f'{analisadas} linha(s) de registros analisada(s) no período disponível; a tela mostra trechos selecionados.')
            if any(not l['varredura']['concluida'] for l in varreduras):
                resumo['observacoes'].append('A leitura dos registros ficou incompleta. Há dados que não foram analisados; tente um período menor.')
            elif analisadas and not any(l['analise_sinais']['linhas_com_marcador'] for l in varreduras):
                resumo['observacoes'].append('Não identifiquei marcadores de erro nas linhas analisadas. Isso não comprova ausência de falhas.')
        if atuais and all(l.get('status') in ('vazio', 'sem_linhas_no_periodo') for l in atuais):
            if all(l.get('status') == 'vazio' for l in atuais):
                resumo['observacoes'].append('O serviço não retornou registros nesta leitura. Isso não comprova ausência de falhas.')
            else:
                resumo['observacoes'].append('Nenhuma linha da amostra tinha um horário verificável dentro do período pedido. Isso não comprova ausência de falhas.')
        for pod in obs.get('pods', []):
            for amostra in sinais_do_pod(pod):
                for sinal in amostra['sinais']:
                    descricao = descrever_registro(sinal['texto'])
                    grupo = grupos.setdefault(descricao, dict(descricao=descricao, linhas=0, horarios=[]))
                    grupo['linhas'] += 1
                    m = re.match(r'^(\d{4}-\d\d-\d\dT\S+)\s', sinal['texto'])
                    if m:
                        try:grupo['horarios'].append(datetime.fromisoformat(m[1].replace('Z', '+00:00')))
                        except ValueError:pass
                if amostra['limitado']:
                    resumo['avisos'].append('A lista de mensagens de erro foi resumida. Há mais linhas nos detalhes da consulta.')
        resumo['avisos'].append('A consulta usa uma amostra dos registros disponíveis; registros antigos podem não estar mais guardados.')
    for grupo in grupos.values():
        horarios = sorted(grupo.pop('horarios'))
        grupo['horario'] = horario_amigavel(horarios[0]) if horarios else None
        resumo['achados'].append(grupo)
    if resumo['achados']:
        resumo['situacao'] = 'Encontrei mensagens de erro nos registros'
    for m in v.get('metricas', []):
        cpu = m.get('cpu_milicores')
        memoria = m.get('memoria_mib')
        resumo['metricas'].append(dict(
            cpu=formatar_processador(cpu),
            memoria=(f'{memoria * 1.048576:.1f}'.replace('.', ',') + ' MB') if isinstance(memoria, (int, float)) else 'Não informado',
            horario=horario_amigavel(m.get('coletado_em')), antiga=m.get('amostra_antiga', False),
        ))
    if v.get('historico_consultado'):
        resumo['historico_resumido'] = [resumir_mensagem_historica(g) for g in resumo['historico']]
        if not resumo['achados'] and any(g['falha'] for g in resumo['historico_resumido']):
            resumo['situacao'] = 'Encontrei falhas em registros anteriores'
        elif not ps and resumo['historico_resumido']:
            resumo['situacao'] = 'Encontrei registros anteriores'
        resumo['avisos'].append('Os registros anteriores não confirmam que a mesma falha esteja acontecendo agora.')
    if v.get('investigacoes_consultadas') and not resumo['registros']:
        resumo['observacoes'].append('Não encontrei investigações salvas para esse serviço no recorte consultado.')
    if v.get('erros'):
        resumo['avisos'].insert(0, 'Parte das informações não pôde ser consultada. Os dados disponíveis estão abaixo; veja os detalhes para identificar a origem da falha.')
        if not ps and not resumo['historico'] and not resumo['metricas'] and not resumo['registros']:
            resumo['situacao'] = 'Não consegui concluir a consulta'
    if v.get('verificacao', {}).get('status') != 'validada':
        resumo['avisos'].append('Os dados consultados estão disponíveis, mas a análise automática não pôde ser confirmada.')
    resumo['avisos'] = list(dict.fromkeys(resumo['avisos']))
    return resumo


# [R5.1, R5.5] Exporta a mesma leitura acessível da tela, com limites e sem inventar conclusões adicionais.
def resumo_para_texto(resumo):
    linhas = [resumo['servico'], resumo['situacao']]
    if resumo['estado_servico'] and resumo['estado_servico'] != resumo['situacao']:
        linhas.append('Estado do serviço: ' + resumo['estado_servico'])
    if resumo['incompleto']:
        linhas.append('Este resultado está incompleto.')
        linhas.extend(resumo['pendencias'])
    if resumo['horario']:
        linhas.append('Consulta em ' + resumo['horario'] + ' (Brasília)')
    linhas.extend(resumo['observacoes'])
    if resumo['periodo']:
        linhas.append(resumo['periodo'])
    for achado in resumo['achados']:
        linhas.append(achado['descricao'] + f" ({achado['linhas']} linha(s) na lista resumida)" +
                      (' · ' + achado['horario'] if achado['horario'] else ''))
    for metrica in resumo['metricas']:
        linhas.append('Processador: ' + metrica['cpu'] + '; memória: ' + metrica['memoria'] +
                      '; medição em ' + metrica['horario'])
    for item in resumo['historico_resumido']:
        linhas.append(item['categoria'] + ': ' + item['descricao'])
        if item['horario']:
            linhas.append('Exemplo registrado em ' + item['horario'])
        if item['detalhe_exemplo']:
            linhas.append(item['detalhe_exemplo'])
    for item in resumo['registros']:
        linhas.append(item.get('sintoma') or 'Investigação sem descrição do sintoma.')
    linhas.extend(resumo['avisos'])
    return '\n\n'.join(linhas)
