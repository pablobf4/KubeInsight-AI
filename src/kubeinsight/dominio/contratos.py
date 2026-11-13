"""Contratos de confiança: LLM seleciona campos; Python apresenta fatos e IDs."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

# [R1.4, R2.6, R5.1] Rejeita campos extras e coerções implícitas nos contratos compartilhados.
class Contrato(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)

# [R1.4, R2.6, R5.1] Preserva a identidade exata da ocorrência histórica e do fragmento usado como evidência.
class Referencia(Contrato):
    registro_id: str
    conteudo_id: str
    chunk_id: str
    aplicacao: str
    ambiente: str
    origem: str
    timestamp_utc: str

# [R1.4, R2.6, R5.1] Define um fato citável com entidade, valor, premissa e trecho literal delimitado.
class Campo(Contrato):
    campo_id: str
    atributo: str
    entidade: str
    valor_json: str
    texto: str
    premissa: str
    trecho_literal: str
    offset_inicio: int = 0
    offset_fim: int

# [R1.4, R2.6, R5.1] Relaciona campos citáveis à ferramenta, ao escopo e ao selo de integridade da execução.
class Fonte(Contrato):
    fonte_id: str
    run_id: str
    escopo: Literal['atual', 'historico', 'investigacao']
    ferramenta: str
    consultado_em_utc: str
    dados: dict
    campos: dict[str, Campo]
    integridade: str

# [R1.4, R2.6, R5.1] Representa o retorno de uma ferramenta com estado e instante de coleta explícitos.
class Observacao(Contrato):
    run_id: str
    ferramenta: str
    status: Literal['ok', 'vazio', 'erro', 'recorte_invalido']
    consultado_em_utc: str
    dados: dict

# [R1.4, R2.6, R5.1] Permite ao modelo selecionar somente uma fonte e um campo, sem inventar texto factual ou IDs.
class Afirmacao(Contrato):
    fonte_id: str
    campo_id: str

# [R1.4, R2.6, R5.1] Restringe hipóteses à categoria não confirmada e a uma fonte conhecida.
class Hipotese(Contrato):
    fonte_id: str
    tipo: Literal['exige_investigacao']

# [R1.4, R2.6, R5.1] Restringe próximos passos a categorias previstas, vinculadas a uma fonte.
class Sugestao(Contrato):
    fonte_id: str
    tipo: Literal['verificar_fluxo', 'revisar_ocorrencia', 'consultar_responsavel']

# [R1.4, R2.6, R5.1] Limita a seleção do modelo a afirmações, hipóteses e sugestões tipadas.
class AnaliseEstruturada(Contrato):
    afirmacoes: list[Afirmacao] = Field(max_length=40)
    hipoteses: list[Hipotese] = Field(max_length=5)
    sugestoes: list[Sugestao] = Field(max_length=5)

# [R1.4, R2.6, R5.1] Descreve etapa, estado e motivo de uma falha sem propagar dados secretos da exceção.
class Diagnostico(Contrato):
    etapa: str
    status: str
    motivo: str
    tipo_erro: str | None = None
