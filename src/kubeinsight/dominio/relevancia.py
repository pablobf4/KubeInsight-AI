"""Filtro temático conservador, distinto de NLI factual e de score de similaridade.

Interseção lexical com expansões explícitas reduz vizinhos claramente alheios;
não é relevância semântica calibrada. Pode bloquear paráfrases úteis. Omissões e
motivo são exibidos; não se proclama recall/precisão sem ground truth.
"""
import re
import unicodedata

# [R5.1] Normaliza palavras para a verificação lexical conservadora de relevância.
def normalizar(texto):
    return ''.join(c for c in unicodedata.normalize('NFKD',texto.casefold()) if not unicodedata.combining(c))

# [R5.1] Exige status HTTP pedido e âncoras temáticas; consulta ampla usa só recorte.
def verificar_relevancia(pergunta,campos,texto='',aplicacao='',ambiente=''):
    """Exige status HTTP pedido e âncoras temáticas; consulta ampla usa só recorte."""
    p=normalizar(pergunta)
    status=re.findall(r'http\s*(\d{3})',p)
    if status and str(campos.get('status_http')) not in status:
        return dict(elegivel=False,motivo='status_http_sem_correspondencia',ancoras=[])
    ignorar=set('a o os as ao aos de da do das dos e em no na nos nas um uma que qual quais como esta estao se por para com sem agora depois verifique verifique consulte consultar procure buscar mostre informe favor somente erros erro historico historicos aplicacao servico ambiente contexto namespace pods pod prontidao prontos metricas cpu memoria investigacoes investigacao registrado registradas registrados registro registros fontes atual atuais login falha falhas tecnica tecnicas interna interno nao consegue usuario sistema auth licitasoft homolog'.split())
    for valor in (aplicacao,ambiente):ignorar.update(re.findall(r'\w+',normalizar(valor)))
    palavras={w for w in re.findall(r'\w+',p) if len(w)>2 and w not in ignorar and not w.isdigit()}
    grupos=[]
    if 'login' in p:grupos.append({'login','senha','credencial','autentica','e-mail'})
    if 'senha' in p:palavras.discard('senha');grupos.append({'senha','password','credencial'})
    if 'http' in palavras:palavras.remove('http')
    if palavras:grupos.append(palavras)
    corpo=normalizar(texto+' '+str(campos.get('mensagem',''))+' '+str(campos.get('tipo_excecao','')))
    encontrados=sorted({w for grupo in grupos for w in grupo if w in corpo})
    elegivel=not grupos or all(any(w in corpo for w in grupo) for grupo in grupos)
    return dict(elegivel=elegivel,motivo='ancora_lexical' if grupos and elegivel else 'consulta_ampla_por_recorte' if not grupos else 'sem_ancora_tematica',ancoras=encontrados)
