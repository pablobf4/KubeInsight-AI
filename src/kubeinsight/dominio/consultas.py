"""NL → intenção/entidades tipadas → templates de ferramentas/SQL controlados.

Extração por vocabulário configurado e datas brasileiras/ISO. Não é SQL livre gerado por LLM.
Ambiguidade que muda recorte pede esclarecimento antes de consultar.
"""
import re
import unicodedata
from datetime import datetime
from pydantic import Field
from kubeinsight.dominio.contratos import Contrato
from kubeinsight.dominio.periodos import extrair_periodo

# [R1.2, R3.5] Contrato tipado de serviço, aplicação, ambiente, intenções, período e pod confirmado.
class Consulta(Contrato):
    servico: str
    aplicacao: str
    ambiente: str
    intencoes: list[str] = Field(min_length=1)
    inicio_utc: str = ''
    fim_utc: str = ''
    pod: str = ''

# [R1.2, R3.5] Sinaliza ambiguidade sem executar ferramentas e pode transportar escopo já confirmado.
class Esclarecimento(ValueError):
    # [R1.2, R3.5] Conserva a mensagem de esclarecimento e as entidades que já podem ser persistidas com segurança.
    def __init__(self,mensagem,*,escopo=None):
        super().__init__(mensagem)
        self.escopo=escopo

# [R1.2, R3.5] Normaliza caixa, acentos e separadores para comparar nomes configurados.
def _nome_normalizado(valor):
    texto=''.join(c for c in unicodedata.normalize('NFKD',valor.casefold()) if not unicodedata.combining(c))
    return re.sub(r'[\s._-]+',' ',texto)

# [R1.2, R3.5] Reconhece prefixos previstos sem misturar serviços que compartilham parte do nome.
def _inicio_compativel(token,servico):
    primeiro=_nome_normalizado(servico).split()[0]
    return _nome_normalizado(token)==primeiro or (token=='work' and primeiro=='worker')

# [R1.2, R3.5] Aceita nomes com espaços/acentos sem confundir pesquisa-preco com worker.
def reconhecer_servicos(pergunta,servicos):
    """Aceita nomes com espaços/acentos sem confundir pesquisa-preco com worker.

    Nomes contidos inteiramente em outro nome reconhecido são descartados.
    Duas menções separadas continuam sendo duas entidades e pedem esclarecimento.
    """
    texto=''.join(c for c in unicodedata.normalize('NFKD',pergunta.casefold()) if not unicodedata.combining(c));encontrados=[]
    for servico,aplicacao in servicos.items():
        for nome in {servico,aplicacao}-{''}:
            tokens=_nome_normalizado(nome).split()
            partes=[r'(?:worker|work)' if i==0 and t=='worker' else re.escape(t) for i,t in enumerate(tokens)]
            trecho=r'[\s._-]+'.join(partes)
            trecho=trecho.replace(r'pesquisa[\s._-]+preco',r'pesquisa(?:[\s._-]+de)?[\s._-]+preco')
            padrao=r'(?<![\w.-])'+trecho+r'(?![\w-]|\.\w)'
            encontrados.extend((servico,m.start(),m.end()) for m in re.finditer(padrao,texto))
    return list(dict.fromkeys(s for s,inicio,fim in encontrados if not any(
        outro!=s and a<=inicio and b>=fim and (a<inicio or b>fim) for outro,a,b in encontrados)))

# [R1.2, R3.5] Reconhece serviços/aplicações/ambientes conhecidos, intenção e período.
def extrair_consulta(pergunta,config,anterior=None,escopo_explicito=None):
    """Reconhece serviços/aplicações/ambientes conhecidos, intenção e período.

    Recebe escopo confiável da UI. Troca de serviço limpa período e ambiente
    anteriores. Pronomes só resolvem dentro da mesma sessão persistida.
    """
    p=pergunta.casefold();ant=anterior or {};exp=escopo_explicito or {}
    servicos=reconhecer_servicos(pergunta,config.servicos)
    alvo=''
    texto_nome=''.join(c for c in unicodedata.normalize('NFKD',p) if not unicodedata.combining(c))
    pedido_pod=re.search(r'\bpod\s+(?:chamado\s+)?([a-z0-9][a-z0-9.-]*)',texto_nome)
    if pedido_pod and pedido_pod[1] not in (
        'do','da','de','dos','das','o','para','com','que','esta','estao',
        'tem','apresenta','apresentam','possui','possuem','foi','ficou',
    ):
        candidato=pedido_pod[1].rstrip('.')
        if candidato not in config.servicos:
            prefixos=[s for s in config.servicos if candidato.startswith(s+'-')]
            if prefixos:
                servicos.append(max(prefixos,key=len));servicos=list(dict.fromkeys(servicos));alvo=candidato
            elif not reconhecer_servicos(candidato,config.servicos) and not any(_inicio_compativel(candidato,s) for s in servicos):
                raise Esclarecimento('Não reconheci o serviço desse pod. Informe o nome exato de um pod do serviço cadastrado ou pergunte pelo serviço.')
    ambientes=[a for a in config.ambientes if re.search(r'\b'+re.escape(a.casefold())+r'\b',p)]
    if len(set(servicos))>1 or len(ambientes)>1: raise Esclarecimento('Informe um serviço e um ambiente por consulta.')
    if exp.get('servico') and servicos and exp['servico'] not in servicos:raise Esclarecimento('A seleção da interface conflita com o serviço da pergunta.')
    if exp.get('ambiente') and ambientes and exp['ambiente'] not in ambientes:raise Esclarecimento('A seleção da interface conflita com o ambiente da pergunta.')
    m=re.search(r'\bservi[çc]o\s+(?:(?:de|do|da)\s+)?([\w.-]+)',p)
    if m and m.group(1) not in config.servicos and m.group(1) not in ('dele','atual') and not any(
        _inicio_compativel(m.group(1),s) for s in servicos):
        raise Esclarecimento('Não reconheci esse serviço. Confira o nome e informe qual serviço deseja consultar.')
    m=re.search(r'\bambiente\s+([\w.-]+)',p)
    if m and m.group(1) not in [a.casefold() for a in config.ambientes]: raise Esclarecimento('Ambiente não cadastrado; esclareça o recorte histórico.')
    servico=exp.get('servico') or (servicos[0] if servicos else ant.get('servico',''))
    if not servico or servico not in config.servicos: raise Esclarecimento('Informe o serviço cadastrado que deseja consultar.')
    mudou=bool(ant.get('servico') and ant['servico']!=servico)
    ambiente=exp.get('ambiente') or (ambientes[0] if ambientes else '' if mudou else ant.get('ambiente',''))
    if ambiente and ambiente not in config.ambientes: raise Esclarecimento('Ambiente não cadastrado.')
    mudou = mudou or bool(ant.get('ambiente') and ambiente!=ant['ambiente'])
    confirmado=dict(servico=servico,aplicacao=config.servicos[servico],ambiente=ambiente)
    inten=[]
    for nome,padrao in [('pods',r'pod|pront|reinici|estado|running|saud|\b(?:ativ[oa]s?|inativ[oa]s?|funcionando|rodando|operando|online|offline|parad[oa]s?|dispon[ií]ve(?:l|is))\b|\bno ar\b'),('metricas',r'm[ée]trica|cpu|mem[óo]ria|milicore'),('historico',r'erro|hist[óo]ric|login|senha|exce[çc]|http'),('investigacoes',r'investiga[çc]')]:
        if re.search(padrao,p): inten.append(nome)
    diagnostico=bool(alvo or re.search(r'(?<![\w-])(?:investig(?:ue|ar|a|ando)|diagn[oó]stic\w*|logs?|eventos?|crashloopbackoff|oomkilled)(?![\w-])',p))
    historico_explicito=bool(re.search(r'hist[óo]ric|\bbase\b|faiss',p))
    # [R3.5, R4.2] Perguntas gerais sobre problemas consultam estado, eventos e logs;
    # uma solicitação explícita de histórico mantém o recorte da base histórica.
    if re.search(r'\b(?:problemas?|falhas?)\b',p) and not historico_explicito:
        diagnostico=True
    # [R3.5, R4.2] Erros/falhas atribuídos a um pod são uma investigação
    # operacional, mesmo sem nome exato: a seleção da UI ou a sessão delimita
    # o serviço. Um pedido explícito de histórico mantém seu significado.
    problema=r'(?:erros?|falhas?|problemas?|exce[çc][aã]o|exce[çc][oõ]es)'
    problema_antes_do_pod=re.search(
        r'\b'+problema+r'\s+(?:n(?:esse|este|aquele)s?|n[oa]s?|em|d(?:esse|este|aquele)s?|d[oa]s?)'
        r'\s+(?:(?:um|uma|o|a|os|as)\s+)?pods?\b',p)
    problema_depois_do_pod=re.search(
        r'\bpods?\b(?:\s+(?:d[oa]s?\s+)?[a-z0-9][\w.-]*)?'
        r'\s+(?:(?:est[aá]|est[aã]o)\s+)?(?:com|tem|t[eê]m|apresenta[m]?|possui|possuem)'
        r'\s+(?:(?:algum[ao]s?|um[ao]s?)\s+)?'+problema+r'\b',p)
    if (problema_antes_do_pod or problema_depois_do_pod) and not historico_explicito:
        diagnostico=True
    if 'historico' in inten and re.search(r'\bhoje\b',p) and not historico_explicito:diagnostico=True
    if diagnostico:
        inten=[i for i in inten if i!='pods']+['diagnostico']
        # "Erros nos logs do pod" é leitura operacional. Histórico exige pedido explícito.
        if not historico_explicito:inten=[i for i in inten if i!='historico']
    if not inten: raise Esclarecimento(f'Você quer verificar se {servico} está em execução, consultar CPU/memória ou procurar erros e investigações?',escopo=confirmado)
    if 'historico' in inten and not config.servicos[servico]:
        raise Esclarecimento(f'O serviço {servico} não tem aplicação histórica mapeada. Não consigo verificar seus erros na base histórica disponível. Para checar estado, eventos e amostras de logs atuais no Kubernetes, pergunte: “Investigue os pods do {servico}”. A consulta à base histórica exige uma aplicação de origem confirmada e dados desse serviço na base.',escopo=confirmado)
    if 'historico' in inten and not ambiente: raise Esclarecimento('Informe o ambiente histórico explicitamente; o contexto Kubernetes não o determina.',escopo=confirmado)
    try:
        periodo=extrair_periodo(pergunta,'America/Sao_Paulo' if diagnostico else 'UTC')
    except ValueError as erro:
        raise Esclarecimento('Período inválido. Use DD-MM-AAAA, DD/MM/AAAA ou ISO8601; confira as datas e a ordem.',escopo=confirmado) from erro
    if not any(i in inten for i in ('historico','investigacoes','diagnostico')) and (periodo or re.search(r'\b(ontem|semana|[úu]ltim[oa]s?)\b',p)):
        raise Esclarecimento('Estas APIs retornam estado/amostra recentes, sem histórico. Deseja uma consulta atual?')
    inicio='' if mudou else ant.get('inicio_utc','');fim='' if mudou else ant.get('fim_utc','')
    # [R3.5, R4.2] O período explícito do diagnóstico se aplica aos logs retidos;
    # estados e métricas continuam sendo observações atuais da API.
    if diagnostico and ('diagnostico' not in ant.get('intencoes',[]) or re.search(r'\b(hoje|agora|atual)\b',p)):
        inicio=fim=''
    if periodo:
        inicio,fim=periodo
    elif diagnostico and re.search(r'\b(ontem|semana|[úu]ltim[oa]s?)\b',p):
        raise Esclarecimento('Informe início e fim dos logs com datas. Estados e eventos são observados na coleta atual.',escopo=confirmado)
    elif re.search(r'\b(ontem|hoje|semana|recentes?|[úu]ltim[oa]s?)\b',p) and any(i in inten for i in ('historico','investigacoes')):
        raise Esclarecimento('Qual período deseja consultar? Informe início e fim com datas, por exemplo 2026-10-27 a 2026-10-28. Datas sem horário são dias completos em UTC.',escopo=confirmado)
    inicio=exp.get('inicio_utc',inicio);fim=exp.get('fim_utc',fim)
    if inicio and fim and datetime.fromisoformat(inicio)>datetime.fromisoformat(fim): raise Esclarecimento('Início posterior ao fim.')
    return Consulta(servico=servico,aplicacao=config.servicos[servico],ambiente=ambiente,intencoes=inten,inicio_utc=inicio,fim_utc=fim,
        pod=(alvo or (ant.get('pod','') if not mudou and not servicos else '')) if diagnostico else '')
