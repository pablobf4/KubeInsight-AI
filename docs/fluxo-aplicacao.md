# Fluxo da aplicação e leitura das rubricas

Os comentários `# [R…]` marcam a responsabilidade de classes, métodos e funções.
São referências de estudo e rastreabilidade; o estado de atendimento está em
[rubricas.md](rubricas.md), conferido com [enunciado.txt](enunciado.txt).

## Consulta principal

```mermaid
sequenceDiagram
    participant U as Streamlit ou CLI
    participant F as Fábrica
    participant C as Conversa
    participant M as Memória SQLite
    participant A as Executor
    participant T as Ferramentas protegidas
    participant V as Verificação
    U->>F: configuração pública e modo
    F-->>U: conversa com dependências reais ou DUMMY
    U->>C: pergunta, usuário, sessão e escopo
    C->>M: recuperar contexto e entidades
    C->>C: preparar consulta tipada e esclarecer ambiguidades
    C->>M: persistir escopo confirmado
    C->>A: RouterChain restringe conjunto de ferramentas
    A->>T: selecionar chamada e argumentos
    T-->>C: observações sanitizadas e fontes identificadas
    C->>V: catálogo, seleção estruturada, coerência e NLI
    V-->>C: afirmações aprovadas, bloqueios e limitações
    C->>M: registrar pergunta e resumo final
    C-->>U: fatos diretos, análise e auditoria
```

1. `ui/web.py` recebe a interação; `ui/cli.py` oferece a entrada de terminal.
   A interface organiza controles e exibição, sem implementar as consultas.
2. `aplicacao/fabrica.py` escolhe o modelo, as ferramentas e o NLI. No modo
   DUMMY os contratos são reproduzíveis; isso não comprova uma API real.
3. `Conversa.invoke` carrega o escopo de usuário/sessão. O pipeline de
   `planejamento.py` reconhece entidades por regras e valida o contrato JSON.
   Ambiguidade interrompe antes de qualquer consulta externa.
4. `RunnableWithMessageHistory` envolve a execução final. O histórico armazena
   mensagens sanitizadas e resumidas; a janela limita o contexto por tokens.
5. `Conversa._executar` usa `RouterChain` para restringir ferramentas e escolhe
   Function calling ou ReAct. O executor escolhe chamadas dentro das opções.
6. `protecao.py` confere intenção e argumentos, preserva o recorte confirmado
   e reutiliza apenas leituras completas idênticas no mesmo turno. Kubernetes,
   SQL e RAG mantêm suas próprias regras de consulta e proveniência.
7. `validacao/analise.py` converte observações em campos citáveis, interpreta a
   seleção estruturada, confere integridade/coerência e aplica NLI. A seleção
   não permite inventar texto factual ou identificadores.
8. `apresentacao.py` constrói a visão e o resumo. `resumo_usuario.py` organiza
   a leitura acessível da tela, sem novas chamadas ao modelo nem mudanças nos fatos.
   Dados originais e auditoria continuam disponíveis nos detalhes. Fatos diretos continuam
   disponíveis se o NLI falhar; a análise fica explicitamente inconclusiva.
9. `Auditoria` registra chamadas, duração e uso medido/estimado, sem copiar
   prompts, logs completos ou raciocínio privado. A sessão recebe o resumo final.

## Fluxos auxiliares

Antes de preparar uma consulta individual, `dominio/consulta_geral.py` reconhece
pedidos explícitos como “Existe algum erro em algum pod hoje?”.
`aplicacao/consulta_geral.py` fixa o período comum e reutiliza a ferramenta
`investigar_pods`, protegida pelo recorte de cada serviço cadastrado. As leituras
são independentes: uma falha preserva as demais observações. O panorama é
determinístico, sem chamada de LLM ou alegação de validação NLI. Metadados são
auditados; a sessão não passa a apontar para o último serviço percorrido.
`ui/consulta_geral.py` mostra cobertura, sinais por pod e fontes indisponíveis;
os registros originais permanecem nos detalhes. A CLI recebe o mesmo panorama.

| Área | Fluxo | Limite para a rubrica |
|---|---|---|
| Consultas em lote | Perguntas → sessões independentes → Runnable batch/stream → resumos paralelos | stream entrega consultas concluídas, sem tokens de um rascunho |
| Comparação de planos | Mesma extração por regras → LCEL ou @chain → Consulta tipada | Não demonstra a mesma chain prompt/LLM/parser nos dois estilos; R1.4/R1.6 parciais |
| Caderno | Anotações → FAISS da sessão → recuperação → ConversationChain com buffer/janela → SQLite | Respostas não passam pelo NLI operacional; memória vetorial ainda fora do executor principal |
| Registros locais | Serviço/sintoma/evidências → INSERT parametrizado → pergunta natural → SELECT parametrizado | Não altera banco legado; schema não filtra ambiente |
| Recuperação | Índice existente → comparação de consultas e/ou expansão de ocorrência | Seed arquivado não é nova busca semântica; distâncias não são probabilidades |
| Avaliação | Dataset → agente DUMMY isolado → fatos, argumentos e trajetória → métricas | Não mede a escolha autônoma de um LLM real nem substitui LangSmith atual |

## Ordem de estudo

Comece em `ui/web.py`, siga `aplicacao/fabrica.py`, `Conversa.invoke` e
`Conversa._executar`. Depois escolha uma ferramenta e acompanhe sua fonte.
Leia `validar_analise` antes de interpretar o estado “validada”. Por fim,
compare os testes de cada etapa com os limites registrados na matriz.

O código não é um operador autônomo do cluster: as ferramentas operacionais
leem fontes. As escritas são locais, para histórico, notas, registros, índices
e auditoria. Uma ocorrência histórica não comprova falha atual, e um pod Ready
não comprova o funcionamento do fluxo de negócio.
