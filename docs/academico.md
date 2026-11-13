# Entrega acadêmica pela aplicação

A sequência antes executada em sete notebooks foi incorporada a módulos Python
e funcionalidades do Streamlit em grande parte. A auditoria do enunciado constatou
seis critérios parciais, descritos em [auditoria-rubricas.md](auditoria-rubricas.md).
A aplicação não abre, interpreta nem executa
arquivos `.ipynb`; Jupyter e kernels não fazem parte das dependências de uso.

## Como executar

Com Python 3.12 na raiz do projeto:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-ui.txt
.\scripts\iniciar.ps1 -Modo demo -Web
```

Em uma instalação nova, copie `.env.example` para `.env` antes de configurar
o modo real. Preserve um `.env` existente. O modo demo usa dados DUMMY e não
faz chamadas OpenAI; NLI é local e pode ficar indisponível sem bloquear fatos diretos.

## Migração dos experimentos

| Etapa anterior | Implementação atual | Como executar no aplicativo |
|---|---|---|
| Chain inicial | `aplicacao/planejamento.py`, `lotes.py`, `academia/conceitos.py` | Chat prepara consultas; Consultas em lote executa batch, stream e comparação LCEL/imperativa; plano JSON aceita validação e erro |
| Ferramentas e ReAct | `aplicacao/react.py`, `ferramentas/` | Selecione Executor ReAct no Assistente e consulte as fontes |
| Memória e investigações | `aplicacao/conhecimento.py`, `registros.py`, `persistencia/memoria.py` | Salve notas, faça dois turnos, compare buffer/janela/vetorial e consulte registros locais |
| FAISS e evolução do índice | `recuperacao/indice.py`, `aplicacao/conhecimento.py` | Salve notas, repita para verificar reuso, crie outra geração e restaure a anterior |
| Falha de recuperação e expansão | `recuperacao/comparacao.py` | Recuperação e índice: expansão local ou comparação semântica no modo real |
| Agente integrado | `aplicacao/integrador.py`, `fabrica.py`, `protecao.py` | Assistente: múltiplas fontes, continuação da conversa, auditoria e validação |
| Avaliação | `academia/execucao.py`, `avaliacao.py` | Avaliações e rubricas: seis casos, métricas, trajetórias, NLI local e evidências datadas |

Caminhos de implementação relativos a `src/kubeinsight/`. Cada área permite
ler conceito e código ou consultar sua implementação pelo mapa de rubricas.

## Evidências e limites

A avaliação offline usa modelo e ferramentas DUMMY; não mede precisão semântica
do LLM real. No modo real, APIs e embeddings utilizam a configuração local.
A expansão local usa um seed de ranking histórico: não é uma nova busca semântica.
O comparador real mede top-3 e expansão separadamente.

As evidências remotas anteriores permanecem identificadas por modo/data em
`artifacts/`. As verificações da integração atual ficam em
`artifacts/auditoria-enunciado.json` e `artifacts/testes-offline.json`.
O PDF foi revisado em 10/11/2026, com estrutura atual, capturas da demonstração,
rubricas e evidências datadas; os experimentos remotos anteriores estão identificados como históricos.
As rubricas R1.4, R1.6, R2.5, R3.2, R5.1 e R5.6 permanecem parciais pelas
lacunas específicas da matriz conferida com o enunciado original.
As respostas conversacionais do caderno são identificadas como não verificadas
por NLI; referências recuperadas não confirmam estado operacional nem causas.

Os sete notebooks, scripts Jupyter, dependências específicas e backups duplicados
foram retirados da árvore ativa. A limpeza está documentada em
`artifacts/limpeza-aplicacao.json`. O baseline necessário às comparações acadêmicas
e as evidências reais anteriores foram preservados em `artifacts/`.

O enunciado agora está em `docs/enunciado.txt`: a seção de entregáveis aceita
notebooks ou scripts necessários. A narrativa da fase 1 menciona notebook; a
entrega por scripts deve evidenciar a mesma chain, hoje ainda parcial.
PDF, vídeo e registro LangSmith continuam obrigatórios conforme o enunciado.
