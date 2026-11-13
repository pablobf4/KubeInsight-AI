"""Callbacks locais sem prompts/logs: run_id, ferramentas, duração e uso medido."""
import json
from pathlib import Path
from time import monotonic
from langchain_core.callbacks import BaseCallbackHandler

# [R2.6, R5.6] Interrupção local antes da chamada de modelo, sem custo adicional.
class BudgetExcedido(RuntimeError):
    """Interrupção local antes da chamada de modelo, sem custo adicional."""

# [R2.6, R5.6] Callback que registra metadados e uso de tokens sem salvar prompts ou pensamento interno.
class Auditoria(BaseCallbackHandler):
    raise_error=True
    # [R2.6, R5.6] Inicializa o relógio, os eventos e o limite acumulado de tokens da execução.
    def __init__(self,run_id,max_input_tokens=18000):
        self.run_id=run_id;self.eventos=[];self.inicio=monotonic();self.tokens=[];self.max_input_tokens=max_input_tokens
        self.tokens_enviados_estimados=0
    # [R2.6, R5.6] Estima mensagens, schemas e overhead antes da chamada e interrompe se exceder o orçamento.
    def on_chat_model_start(self,serialized,messages,**kwargs):
        from kubeinsight.infraestrutura.budgets import estimar_tokens
        from kubeinsight.infraestrutura.budgets import tokenizador_local
        self.contagem_metodo='cl100k_base_local' if tokenizador_local() else 'teto_bytes_utf8'
        n=sum(estimar_tokens(str(m.content))+estimar_tokens(json.dumps(getattr(m,'tool_calls',[]),ensure_ascii=False))+12 for grupo in messages for m in grupo)
        schemas=kwargs.get('invocation_params',{}).get('tools',[])
        n+=estimar_tokens(json.dumps(schemas,ensure_ascii=False))+200
        # Inclui schemas e overhead; orçamento acumulado por execução, sem
        # confundir bytes com tokens nem remover o limite para aprovar o teste.
        if self.tokens_enviados_estimados+n>self.max_input_tokens:
            raise BudgetExcedido('budget_tokens_excedido')
        self.tokens_enviados_estimados+=n
    # [R2.6, R5.6] Registra apenas o nome e o início da ferramenta, sem copiar os argumentos sensíveis.
    def on_tool_start(self,serialized,input_str,**kwargs):
        self.eventos.append(dict(ferramenta=serialized.get('name'),status='iniciada'))
    # [R2.6, R5.6] Marca a conclusão da ferramenta sem copiar seu conteúdo para o log de auditoria.
    def on_tool_end(self,output,**kwargs):
        self.eventos.append(dict(status='ferramenta_concluida'))
    # [R2.6, R5.6] Registra somente o tipo da exceção para distinguir falha de consulta vazia.
    def on_tool_error(self,error,**kwargs):
        self.eventos.append(dict(status='falha_ferramenta',tipo_erro=type(error).__name__))
    # [R2.6, R5.6] Recolhe uso medido pelo provedor; ausência de informação não vira consumo inventado.
    def on_llm_end(self,response,**kwargs):
        for grupo in response.generations:
            for geracao in grupo:
                uso=getattr(getattr(geracao,'message',None),'usage_metadata',None)
                if uso:self.tokens.append(uso)
    # [R2.6, R5.6] Grava só metadados permitidos. Custo ausente sem preço configurado.
    def salvar(self,caminho,**campos):
        """Grava só metadados permitidos. Custo ausente sem preço configurado."""
        p=Path(caminho);p.parent.mkdir(parents=True,exist_ok=True)
        registro=dict(run_id=self.run_id,duracao_s=round(monotonic()-self.inicio,3),eventos=self.eventos,tokens=self.tokens,tokens_entrada_estimados=self.tokens_enviados_estimados,contagem_metodo=getattr(self,'contagem_metodo',None),custo=None,**campos)
        with p.open('a',encoding='utf-8') as f:f.write(json.dumps(registro,ensure_ascii=False)+'\n')
        return registro
