"""Configuração central, sem inferir ambiente histórico pelo contexto Kubernetes."""
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from kubeinsight.infraestrutura.caminhos import RAIZ_PROJETO
from kubeinsight.validacao.analise import REVISION_NLI

# [apoio R1.1, R2.6] Agrupa modos, serviços e limites públicos usados pelas fábricas e pelo cache da interface.
@dataclass
class Configuracao:
    raiz: Path = field(default_factory=lambda:RAIZ_PROJETO)
    modo: str = 'demo'
    estrategia_agente: str = 'tools'
    contexto: str = ''
    namespace: str = 'default'
    servicos: dict = field(default_factory=lambda:{'auth':'LicitaSoft.Auth','worker-email':'LicitaSoft.WorkerEmail'})
    ambientes: list = field(default_factory=lambda:['Homolog'])
    modelo: str = 'gpt-4o-mini'
    revision_nli: str = REVISION_NLI
    nli_local: bool = True
    confiar_indice: bool = False
    indice: str = 'data/faiss/logs_v1'
    timeout: int = 30
    max_iteracoes: int = 5
    max_output_tokens: int = 1500
    max_input_tokens: int = 18000
    langsmith_tracing: bool = False
    langsmith_project: str = 'kubeinsight-app'
    langsmith_avaliacao: bool = False
    langsmith_dataset: str = 'kubeinsight-app-uso'

    # [apoio R1.1, R2.6] Lê .env sem sobrepor variáveis do processo; valida antes de conectar.
    @classmethod
    def do_ambiente(cls, raiz=None):
        """Lê .env sem sobrepor variáveis do processo; valida antes de conectar."""
        from dotenv import load_dotenv
        raiz=Path(raiz or RAIZ_PROJETO)
        load_dotenv(raiz/'.env',override=False)
        # [apoio R1.1, R2.6] Lê uma variável do projeto com valor padrão, sem substituir variáveis existentes.
        def v(nome,padrao): return os.getenv('KUBEINSIGHT_'+nome,padrao)
        c=cls(raiz=raiz,modo=v('MODE','demo'),estrategia_agente=v('AGENT','tools'),contexto=v('CONTEXT',''),namespace=v('NAMESPACE','default'),
            servicos=json.loads(v('SERVICES','{"auth":"LicitaSoft.Auth","worker-email":"LicitaSoft.WorkerEmail"}')),
            ambientes=json.loads(v('ENVIRONMENTS','["Homolog"]')),modelo=v('MODEL','gpt-4o-mini'),
            revision_nli=v('NLI_REVISION',REVISION_NLI),nli_local=v('NLI_LOCAL_ONLY','true').lower()=='true',
            confiar_indice=v('TRUST_INDEX','false').lower()=='true',indice=v('INDEX','data/faiss/logs_v1'),timeout=int(v('TIMEOUT','30')),
            max_iteracoes=int(v('MAX_ITERATIONS','5')),max_output_tokens=int(v('MAX_OUTPUT_TOKENS','1500')),
            max_input_tokens=int(v('MAX_INPUT_TOKENS','18000')),
            langsmith_tracing=os.getenv('LANGSMITH_TRACING','false').strip().lower()=='true',
            langsmith_project=os.getenv('LANGSMITH_PROJECT','kubeinsight-app').strip() or 'kubeinsight-app',
            langsmith_avaliacao=os.getenv('LANGSMITH_EVALUATION','false').strip().lower()=='true',
            langsmith_dataset=os.getenv('LANGSMITH_DATASET','kubeinsight-app-uso').strip() or 'kubeinsight-app-uso')
        c.validar();return c

    # [apoio R1.1, R2.6] Rejeita modo/escopo/budgets inválidos; não imprime configurações secretas.
    def validar(self):
        """Rejeita modo/escopo/budgets inválidos; não imprime configurações secretas."""
        import re
        if self.modo not in ('demo','real'): raise ValueError('Modo deve ser demo ou real.')
        if self.estrategia_agente not in ('tools','react','langgraph','plan_execute','supervisor'):
            raise ValueError('Estratégia deve ser tools, react, langgraph, plan_execute ou supervisor.')
        if not self.namespace or not self.servicos or not self.ambientes: raise ValueError('Configure namespace, serviços e ambientes históricos.')
        # Valor vazio significa serviço operacional sem aplicação histórica
        # confirmada. Nunca equivale a uma busca histórica sem filtro.
        if not all(isinstance(k,str) and isinstance(v,str) and k for k,v in self.servicos.items()): raise ValueError('Mapa de serviços inválido.')
        if not re.fullmatch(r'[a-f0-9]{40}',self.revision_nli): raise ValueError('Revisão NLI deve ser commit.')
        if not 1<=self.max_iteracoes<=8 or not 1<=self.timeout<=60 or not 100<=self.max_output_tokens<=4000: raise ValueError('Budgets fora dos limites.')
        if self.max_input_tokens<1000: raise ValueError('Budget de entrada muito pequeno.')
        if self.modo=='real' and not self.contexto: raise ValueError('Configure contexto Kubernetes explicitamente.')
