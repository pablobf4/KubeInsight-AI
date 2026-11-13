"""Construtos explícitos da disciplina, compatíveis com langchain-classic.

Não exige instalar versões legadas no ambiente principal. A demonstração
offline usa modelos falsos declarados; o núcleo operacional fica no integrador.
"""
from langchain_classic.chains.router.base import RouterChain
from langchain_core.embeddings import Embeddings
import hashlib
import math
import re

# [R2.3, R3.2] RouterChain explícita por intenção; não é roteamento semântico por LLM.
class RoteadorConsulta(RouterChain):
    """RouterChain explícita por intenção; não é roteamento semântico por LLM."""
    # [R2.3, R3.2] Declara a entrada pública exigida pelo contrato RouterChain.
    @property
    def input_keys(self):return ['input']
    # [R2.3, R3.2] Escolhe a rota pelas intenções tipadas e devolve os argumentos das próximas etapas, sem usar um LLM.
    def _call(self,inputs,run_manager=None):
        p=inputs['input'].casefold()
        intencoes=inputs.get('intencoes')
        if intencoes:
            grupos=set('historico' if i=='historico' else 'investigacoes' if i=='investigacoes' else 'operacional' for i in intencoes)
            destino=next(iter(grupos)) if len(grupos)==1 else 'combinada'
        else:
            destino='historico' if re.search(r'hist[óo]ric|erro|senha',p) else 'operacional'
        return {'destination':destino,'next_inputs':{'input':inputs['input'],'intencoes':intencoes or []}}

# [R2.3, R3.2] Vetores lexicais determinísticos DUMMY; não representam embeddings OpenAI.
class EmbeddingsDummy(Embeddings):
    """Vetores lexicais determinísticos DUMMY; não representam embeddings OpenAI."""
    # [R2.3, R3.2] Gera os vetores lexicais locais dos textos de demonstração.
    def embed_documents(self,texts):return [self.embed_query(t) for t in texts]
    # [R2.3, R3.2] Distribui palavras por hash e normaliza o vetor; não simula qualidade de embeddings semânticos.
    def embed_query(self,text):
        vetor=[0.]*32
        for palavra in re.findall(r'\w+',text.casefold()):
            i=int(hashlib.sha256(palavra.encode()).hexdigest()[:8],16)%len(vetor);vetor[i]+=1
        norma=math.sqrt(sum(x*x for x in vetor)) or 1.
        return [x/norma for x in vetor]
