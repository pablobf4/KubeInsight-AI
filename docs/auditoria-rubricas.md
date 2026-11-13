# Auditoria do enunciado e da aplicação

Conferência em 30/10/2026 com o [enunciado integral](enunciado.txt), os módulos
ativos, os testes e as evidências locais. Não foram feitas novas chamadas pagas
ou publicações no LangSmith nesta auditoria.

**Não é possível confirmar todas as rubricas: 23 têm implementação ou evidência
identificada e 6 estão parciais.** Os estados não significam aprovação do professor.
A [matriz](rubricas.md) e `rubricas.json` incluem a redação oficial de cada item.

## Lacunas concretas

| ID | O que existe | O que falta para confirmação integral |
|---|---|---|
| R1.4 | Parser JSON na preparação determinística e saída estruturada na análise final | Demonstrar a chain inicial prompt → LLM → parser JSON com erro tratado |
| R1.6 | LCEL e @chain equivalentes para extração tipada; justificativa da composição | Executar os mesmos componentes prompt/modelo/parser nos dois estilos |
| R2.5 | PTCF, orientação por exemplo, ações e argumentos observáveis | Conjunto few-shot entrada/ação/resultado avaliado e planos/justificativas resumidas para ambiguidades |
| R3.2 | Janela SQLite no chat e busca vetorial no caderno auxiliar | Recuperar e atualizar memórias relevantes no mesmo executor conversacional principal |
| R5.1 | NLI de campos, integridade, coerência por entidade/atributo/momento e bloqueios | Avaliar a resposta publicada em relação às evidências com casos representativos de sustentação, contradição e neutralidade |
| R5.6 | Script de avaliação e experimento LangSmith histórico com seis casos | Reavaliar a versão final após a migração e associar resultados aos hashes do código e dataset |

Os comentários de rubrica indicam onde estudar a implementação e suas partes
de apoio. Eles não são prova de atendimento. Os testes offline verificam contratos
e políticas; resultados DUMMY não comprovam compreensão semântica ou API externa.

## Entregáveis do enunciado

| Entregável | Constatação |
|---|---|
| Código/notebook completo e reprodutível | Os entregáveis finais aceitam notebooks **ou scripts necessários** e exigem alternativas DUMMY. A narrativa da fase 1 menciona notebook; manter a ressalva ao apresentar apenas scripts. A aplicação possui demonstrações executáveis, com as seis lacunas acima. |
| Relatório técnico PDF | Revisado em 10/11/2026, após esta auditoria, e sobrescrito no caminho exigido. A fonte descreve a aplicação atual, mantém 23 critérios com evidência e seis parciais e distingue registros históricos de novas verificações. |
| Registro LangSmith | Há export e referência de experimento real anterior com seis casos e métricas. Não confirma a versão atual; R5.6 permanece parcial. |
| Vídeo real com tela e webcam | Não foi localizado vídeo no projeto. Isso não permite afirmar se o aluno já o mantém no Drive. É necessário apresentar ferramenta/API real e memória entre turnos, testar o acesso por link e submeter conforme o portal. |

O prazo transcrito é 09/11/2026 às 23:59; o texto não identifica o fuso do portal.
Nenhum arquivo ou vídeo foi enviado/publicado pelo agente.

## Limpeza e documentação

Foram removidos aliases de importação, backups duplicados, índices DUMMY de
notebooks, logs temporários, metadados obsoletos e scripts redundantes. Imports
de testes e comandos foram direcionados aos módulos canônicos.

Foram preservados runtime, configuração local, dados e índices em uso, além de
datasets, regressões, scripts de avaliação/manutenção e evidências necessárias
para reproduzir os resultados exigidos pelo enunciado. Esses arquivos acadêmicos
não são todos necessários para abrir o Streamlit, mas removê-los prejudicaria
a reprodutibilidade pedida no próprio trabalho.

As remoções e seus hashes constam em `artifacts/limpeza-aplicacao.json`.
As 220 classes, métodos e funções do aplicativo receberam comentários com
rubricas e responsabilidades. A inserção dos comentários preservou a AST;
imports e testes foram ajustados para retirar os aliases. O [fluxo comentado](fluxo-aplicacao.md)
explica a coordenação e distingue o caderno auxiliar do agente principal.

A verificação final é registrada em `artifacts/auditoria-enunciado.json` e
`artifacts/testes-offline.json`, com as contagens efetivamente executadas.
