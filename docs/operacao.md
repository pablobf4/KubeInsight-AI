# Operação do KubeInsight AI

## Configuração e inicialização

Use Python 3.12 e o ambiente `.venv` na raiz. `.env.example` fornece a estrutura;
as credenciais reais ficam em `.env`. Nunca substitua esse arquivo durante uma
atualização. Após alterar configuração ou atualizar código, reinicie o Streamlit.

```powershell
.\scripts\iniciar.ps1 -Modo real -Web
```

Abra o endereço local exibido. Informe o serviço na pergunta e, para registros
históricos, também o ambiente. Não há seletores de serviço ou ambiente na lateral.
Informações confirmadas podem ser reutilizadas na mesma conversa; ambiguidades
exigem esclarecimento antes de consultar as fontes.
“Nova conversa” começa outra conversa sem apagar o histórico persistido anterior.

A navegação diária oferece Conversar, Várias consultas e Minhas anotações. O
resumo mostra dados e mensagens em linguagem acessível, com horários de Brasília.
Para ver logs, referências, parâmetros e auditoria originais, ative os detalhes
da resposta. Consultas incompletas continuam sinalizadas na leitura inicial.
Opções avançadas reúne estratégia do agente, busca/índice e avaliações acadêmicas.

Um consumo positivo pequeno de processador é exibido como `< 0,01 núcleo`, sem
arredondar para zero ou inventar porcentagens da capacidade. Em consultas mistas,
falhas de registros anteriores recebem destaque próprio e o estado observado
do serviço continua separado. Solicitações recusadas por regras ou validação
não são automaticamente apresentadas como falhas atuais do sistema. Explicações
de mensagens conhecidas preservam o texto original nos detalhes, e motivos
específicos de um exemplo não são generalizados para outras ocorrências.

Para CLI use `-Modo real` sem `-Web`; `sair` encerra. Para demonstração, use
`-Modo demo`. `-SemNLI` permite CLI de demonstração sem o modelo local.

## Consultas

- “Worker pesquisa preço está ativa?” consulta prontidão e estado dos pods.
- “Tem algum erro hoje work pesquisa de preço?” consulta logs do Kubernetes.
- “Investigue o pod do auth” reúne estados, eventos e logs.
- “Existe algum problema no serviço de pagamento?” investiga estado, eventos e logs disponíveis; a expressão “serviço de” não faz parte do nome cadastrado.
- “Investigue o pod pesquisa de preço do dia 28-10-2026 até 30-10-2026” filtra os logs retidos nesse intervalo.
- “E as métricas dele?” usa o serviço da mesma sessão para CPU/memória.
- “Erros históricos do auth em Homolog” consulta o índice histórico local.
- “Investigações do auth” lê registros existentes no SQLite.
- “Existe algum erro em algum pod hoje?” verifica os serviços cadastrados na conexão atual e apresenta um panorama por serviço/pod.
- “Quais pods apresentaram erros hoje?” e “Quais serviços tiveram falhas hoje?” também iniciam essa verificação geral.

A consulta geral também aceita um intervalo com datas. O pedido explícito é de
todos os serviços cadastrados. Usa a mesma ferramenta de investigação, sem síntese de LLM: mostra
marcadores de erro, estado observado, falta de registros e leituras incompletas.
Esse reconhecimento ocorre antes da escolha de Function calling ou ReAct;
a consulta geral funciona com qualquer uma dessas opções selecionada.
Um serviço com falha não impede a tentativa dos demais; nomes não cadastrados e
uma solicitação explícita de base histórica não ampliam o escopo silenciosamente.
Para aprofundar ou continuar com pronomes, informe um serviço específico.

Até trinta serviços podem iniciar leitura, com orçamento de noventa segundos
verificado entre serviços. Uma leitura já iniciada continua sujeita ao prazo de
45s da investigação; o limite de noventa segundos não interrompe essa chamada em
curso. Serviços restantes aparecem como não verificados. A cobertura exclui
outros contextos, namespaces e serviços fora do cadastro. A auditoria local
registra metadados de execução; o histórico da conversa recebe somente um resumo.

Dentro da mesma pergunta, chamadas iguais de uma ferramenta reutilizam a coleta
concluída e geram uma única observação para análise e exibição. Uma nova pergunta
faz uma nova coleta. Falhas e coletas parciais permitem outra tentativa; argumentos
diferentes são tratados como consultas distintas e continuam sujeitos ao escopo.

Uma tentativa bloqueada por argumentos fora do recorte, seguida de uma chamada
correta e completa da mesma ferramenta, permanece na trajetória e na auditoria.
Ela aparece nos detalhes como tentativa corrigida, sem criar um aviso de fonte
indisponível no resumo. Falhas reais de leitura, tentativas sem correção e coletas
parciais continuam sinalizadas. Diagnóstico dos pods e investigações salvas no
banco recebem descrições distintas quando há uma pendência.

Serviços são associados ao cadastro de labels `app`. Espaços e acentos são
normalizados; “work” também resolve nomes de “worker” cadastrados. Pedidos com
mais de um serviço exigem esclarecimento. O ambiente histórico é explícito e
não é inferido do contexto Kubernetes.

O cadastro tem 13 serviços operacionais. Histórico está mapeado para api, auth,
integracao-pncp, pagamento, pesquisa-preco e signalr. Os demais continuam
consultáveis no Kubernetes, mas exigem origem confirmada para pesquisa histórica.
O banco de investigações não permite separar registros por aplicação ou ambiente.
Registros sem classificação de origem não são apresentados como incidentes reais.

## Logs e detalhes

Sem período explícito, a investigação usa logs desde 00:00 do dia da coleta em
America/Sao_Paulo. A varredura lê o fluxo retido sem limitar a busca às últimas
cem linhas: até 64 MiB por log e 128 MiB por investigação, dentro do prazo de
45s. Níveis Serilog como `[14:44:30 ERR]` são reconhecidos, além dos formatos
JSON, Error/fail e exceções declaradas. Uma leitura interrompida por tempo,
volume ou falha fica explicitamente incompleta, mesmo que não encontre erros.

A exibição guarda até vinte linhas com marcadores e seleciona contexto dos
primeiros sinais; sem sinais, mostra uma amostra recente. A amostra de contexto
tem cem linhas e 8 KiB no dia atual, ou mil linhas e 64 KiB com intervalo. As
contagens de linhas analisadas se referem à varredura, não ao trecho exibido.
Logs e sinais não são enviados ao modelo de orquestração. O tracing opcional
do LangSmith pode registrar esses dados nas saídas das ferramentas.
Com intervalo, aceita
DD-MM-AAAA, DD/MM/AAAA ou ISO8601; datas sem horário são dias completos em Brasília
quando a consulta inclui diagnóstico. O fim efetivo é limitado à coleta atual.
Há limites de cinco pods, cinco containers por pod e vinte eventos por pod,
com prazo total de 45s. O intervalo explícito apresenta até mil linhas de contexto
por log, sem limitar a leitura às últimas cem linhas antes do filtro.
O limite final é aplicado localmente pelos timestamps; linhas sem timestamp
verificável são excluídas e contadas, sem atribuição arbitrária ao período.

São amostras, não o histórico completo. O estado, as reinicializações e os eventos
são observados agora; apenas os logs são filtrados pelo intervalo. A data de
criação do pod é exibida. Pods removidos e arquivos de log rotacionados não são
recuperados por esta leitura; uma base centralizada é necessária nesses casos.
Eventos podem expirar. Logs
anteriores são solicitados quando há reinicialização ou estado anterior registrado.
O UID do pod é reconfirmado ao final; leituras com identidade alterada são
descartadas. Não são executados comandos nem criados containers de debug.

Marcadores explícitos como Error, fail, Fatal, Critical e exceção declarada são
destacados por linha, container e instância atual/anterior. Isso não identifica
todos os formatos nem confirma causa ou quantidade de incidentes. Uma amostra
vazia ou sem marcadores não comprova ausência de falhas.

No histórico, abra “Ver registros e horários”, escolha a ocorrência e consulte
“Exceção completa”, “Stack trace” e “Requisição e correlação”. Os detalhes vêm do
registro original. Campos ausentes são informados; exceção e stack trace têm
limites de 12 mil e 20 mil caracteres, com aviso de corte. Credenciais comuns
recebem máscara, que não equivale a anonimização completa. Revise antes de compartilhar.

Logs e detalhes extensos ficam na resposta local, fora do contexto de orquestração,
do catálogo de seleção do LLM e das premissas do NLI. Com o tracing do LangSmith
habilitado, os dados capturados nas entradas e saídas também são enviados ao serviço.

## Acompanhar o chat no LangSmith

No `.env`, configure uma `LANGSMITH_API_KEY` válida, `LANGSMITH_TRACING=true`
e `LANGSMITH_PROJECT=kubeinsight-app`. Reinicie o Streamlit e use o chat normalmente.
No LangSmith, abra **Tracing Projects → kubeinsight-app**. Cada pergunta gera
uma execução **KubeInsight AI**, incluindo as chamadas do modelo e das ferramentas,
quando usadas. Consultas gerais e pedidos de esclarecimento também são registrados.
Os metadados identificam o modo demo/real e agrupam os turnos da mesma sessão.

O rastreamento envia perguntas, respostas e dados retornados pelas ferramentas.
As máscaras de credenciais existentes não equivalem a anonimização completa.
Para desativar, configure `LANGSMITH_TRACING=false` e reinicie a aplicação.
Não é necessário executar `scripts/avaliar_langsmith.py` para acompanhar o uso.
Para avaliar cada conversa automaticamente, configure também
`LANGSMITH_EVALUATION=true` e `LANGSMITH_DATASET=kubeinsight-app-uso` e reinicie.
Os feedbacks aparecem nas execuções em **Tracing**. As perguntas são coletadas em
**Datasets & Experiments**, nos datasets `kubeinsight-app-uso-real` e
`kubeinsight-app-uso-demo`, conforme o modo usado. Se a página estiver filtrada
por agente, use **View all datasets** ou o link direto exibido no aplicativo.

São calculadas presença de resposta, cobertura das consultas planejadas,
argumentos no escopo, aderência das ferramentas ao plano, sucesso das ferramentas, integridade das citações e média
dos escores NLI válidos (incluindo candidatos bloqueados). Cada métrica tem seu
denominador. NLI indisponível ou ausência de citações resulta em não aplicável,
sem atribuir nota perfeita nem zero. Não há chamada adicional ao LLM para avaliar.
As métricas de fluxo comparam a execução ao plano resolvido pelo próprio sistema;
não provam que ele interpretou corretamente a pergunta. NLI e integridade também
não certificam a correção semântica ou a relevância da resposta inteira.

Os exemplos coletados contêm a pergunta e o escopo resolvido, com link para o
trace original, **sem respostas de referência**. Ficam no split `revisao_pendente`.
O contexto resolvido ajuda a revisar perguntas com pronomes, mas reproduzir
consultas dependentes de dados atuais exige controlar as fontes. Antes de usar
esse material como benchmark, revise e adicione gabaritos independentes.

A publicação ocorre em segundo plano numa fila de até 32 consultas. Em
**Opções avançadas → Avaliações e rubricas → Avaliação automática do uso**,
consulte as métricas, os links e o estado do envio; clique **Atualizar avaliações**.
Os últimos 20 relatórios aparecem nessa tela. Todos os relatórios locais ficam
em `data/avaliacoes/`, com estados `pendente`, `enviado`, `erro` ou `fila_cheia`.
Falhas de rede não interrompem o chat e não são apresentadas como envio concluído.
Não há reenvio automático dos relatórios com erro ou fila cheia nesta versão.

`LANGSMITH_EVALUATION=false` desativa avaliações/coleta e mantém o tracing;
`LANGSMITH_TRACING=false` desativa ambos. O script `scripts/avaliar_langsmith.py`
continua disponível para experimentos separados nos seis casos predefinidos.

## Dados e falhas

- `data/kubeinsight.db`: banco de investigações, consultado em modo de leitura.
- `data/sessoes/`: memória própria e escopos por sessão.
- `data/raw/logs_erros.json`: origem das ocorrências históricas.
- `data/faiss/`: índices e gerações, incluindo versões de rollback.
- `data/cache/tokenizer/`: vocabulário BPE verificado por hash.
- `data/auditoria/runs.jsonl`: metadados de execução, sem logs completos ou chaves.

Sem chave OpenAI, o modo real não inicializa. Acesso negado, timeout ou dependência
indisponível aparecem como falhas de leitura, não como zero ocorrências. Dados
diretos disponíveis permanecem visíveis quando a análise automática falha.

O NLI roda em CPU e usa cache local do modelo/tokenizer no commit
`8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c`. Se for necessário autorizar o download
do modelo, configure `KUBEINSIGHT_NLI_LOCAL_ONLY=false`. Os limiares são
experimentais: suporte estimado não comprova saúde completa, causa ou verdade.

## Manutenção do índice

A busca histórica prioriza mensagens de erro vinculadas às mesmas ocorrências
dos candidatos vetoriais. O ranking usa até 12 candidatos e até cinco referências
por candidato, respeitando aplicação, ambiente e período antes da seleção. A
identidade da ocorrência inclui origem, aplicação, ambiente, ID e timestamp.
Referências de uma mensagem compartilhada ficam restritas às ocorrências que
motivaram sua promoção, com indicação de referências omitidas.

O top-3 final pode diferir do top-3 vetorial puro. Cada distância L2 continua
pertencendo ao próprio trecho; `ranking` registra o candidato que motivou a posição.
Na comparação da interface, as duas ordenações e a expansão vetorial aparecem
separadamente. Não há reconstrução do índice nem embeddings novos dos documentos.
Não é um reranker semântico calibrado ou garantia de relevância universal.

Faça backup do índice e da origem antes de atualizar; use um operador por vez.
Nunca edite o arquivo de origem enquanto uma atualização estiver em andamento.

```powershell
# Atualizar com a origem local revisada; somente conteúdos novos geram embeddings.
.\.venv\Scripts\python.exe scripts\atualizar_indice.py

# Reativar uma geração completa previamente validada.
.\.venv\Scripts\python.exe scripts\atualizar_indice.py --rollback HASH_COMPLETO
```

Para migrar um v1 próprio ainda não migrado, use `--migrar-v1 --confiar-v1` e
configure `KUBEINSIGHT_INDEX=data/faiss/logs_v2`. A migração inicial restaura o
snapshot v1; não a execute sobre uma base v2 já atualizada. Não carregue pickle
de terceiros. Não apague gerações ou bancos automaticamente.

## Estrutura acadêmica e código ativo

O aplicativo usa os módulos canônicos de `src/kubeinsight`, sem aliases ou
executor Jupyter. Datasets, testes, ferramentas de avaliação e evidências
necessárias para reproduzir resultados foram preservados conforme o enunciado.
Consulte a [execução acadêmica](academico.md) e as [lacunas auditadas](auditoria-rubricas.md).

Backups duplicados, temporários e scripts redundantes foram removidos; o registro
está em `artifacts/limpeza-aplicacao.json`. O baseline acadêmico necessário às
comparações permanece em `artifacts/baseline`. `.env`, `.venv`, bancos de histórico,
logs de origem, índices e cache local do tokenizador foram preservados.
