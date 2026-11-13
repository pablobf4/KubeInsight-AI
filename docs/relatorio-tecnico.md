# KubeInsight AI
<!-- data: 10 de novembro de 2026 -->

## 1. Problema, domínio e arquitetura

Equipes de desenvolvimento precisam relacionar o relato de um usuário ao serviço afetado, ao estado do Kubernetes e aos registros disponíveis. A investigação manual exige alternar entre pods, métricas, logs, histórico de erros e investigações anteriores. O KubeInsight AI reúne essas consultas em uma aplicação conversacional, com fontes identificadas e limites explícitos.

O domínio demonstrado é um conjunto de serviços de uma aplicação no Kubernetes. O cadastro operacional contém 13 serviços; a conexão das evidências reais aponta para o contexto `homolog-licitasoft_cluster`, namespace `default`. Ambiente histórico e aplicação de origem são filtros próprios: o nome do contexto não os determina.

O objetivo é apoiar a identificação de sinais e localizar evidências. O sistema tem maturidade de protótipo assistivo integrado: lê o cluster e preserva estado local, sem remediar recursos. As escritas locais atendem memória, notas, registros de investigação, auditoria e índices. Running ou Ready não comprovam sucesso do fluxo de negócio; uma falha histórica não comprova ocorrência atual.

<!-- arquitetura -->

Figura 1. Fluxo individual compartilhado por CLI e Streamlit. A fábrica monta as dependências; cada pergunta recupera contexto, resolve o escopo e aciona ferramentas protegidas. A validação recebe campos controlados das fontes. A consulta geral de serviços usa um caminho determinístico separado, sem síntese de LLM ou NLI.

As responsabilidades estão em `ui/`, `aplicacao/`, `dominio/`, `ferramentas/`, `persistencia/`, `recuperacao/`, `validacao/`, `infraestrutura/` e `academia/`, dentro de `src/kubeinsight/`. Os pontos de entrada são `app.py` e `python -m kubeinsight`. A coordenação fica em `aplicacao/integrador.py`.

<!-- pagina -->

## 2. Evolução e decisões técnicas

Os experimentos inicialmente organizados em sete notebooks foram incorporados, em grande parte, às funções da aplicação. Os notebooks e o executor Jupyter não pertencem à árvore ativa. A entrega atual usa scripts e módulos reproduzíveis; experimentos anteriores são identificados como históricos. O enunciado integral está em `docs/enunciado.txt` e admite notebooks ou scripts necessários. A narrativa da fase inicial menciona notebook; as lacunas da implementação por scripts são explicitadas na matriz.

| Fase | Implementação atual | Decisão e limite |
|---|---|---|
| Chain e composição | planejamento.py, lotes.py e conceitos.py | Templates, LCEL, @chain, batch e stream. O plano é extraído por regras; falta a chain completa prompt/LLM/parser nos dois estilos. |
| Ferramentas e agente | fabrica.py, integrador.py e react.py | Function calling e ReAct usam contratos e escopo protegido. O modo real usa OpenAI; demo usa modelo determinístico DUMMY. |
| Memória | persistencia/memoria.py e conhecimento.py | Histórico e escopo por usuário/sessão no agente. O caderno usa buffer/janela; sua recuperação vetorial está fora do executor principal. |
| RAG e fontes | ferramentas/rag.py e recuperacao/ | FAISS existente, filtros por ocorrência e ranking de mensagens. Similaridade é separada de suporte factual. |
| Verificação e avaliação | validacao/analise.py e academia/ | Referências, coerência por campo, NLI e trajetória. Resultados locais e remotos têm modos e datas distintos. |

LangChain/classic foi mantido pela composição modular e pelos construtos exigidos, como AgentExecutor, initialize_agent e ConversationBufferMemory. Algumas APIs emitem avisos de depreciação no ambiente fixado. LangGraph foi considerado pela explicitação de estado e transições; Semantic Kernel, pela organização de funções e plugins. A comparação é documental, sem benchmark entre frameworks.

A leitura segundo CoALA distingue contexto de trabalho, episódios persistidos, conhecimento recuperável e procedimentos. SQLite guarda histórico e escopo; FAISS guarda conhecimento indexado; regras e guias são procedimentos versionados, sem aprendizado procedural automático. Mem0 e Zep foram comparados documentalmente e não foram instalados ou testados. A opção local favorece inspeção e rastreabilidade neste protótipo.

Fundamentação: `docs/decisoes.md`. Fluxo por função: `docs/fluxo-aplicacao.md`. A existência de uma API ou de um comentário no código não comprova atendimento integral a uma rubrica.

<!-- pagina -->

## 3. Agente integrado e memória entre turnos

`aplicacao/fabrica.py` valida a configuração e seleciona dependências por modo. No modo real, monta ChatOpenAI, ferramentas Kubernetes, FAISS e SQLite, além do NLI local. Dependência indisponível produz erro tipado, sem fabricar uma consulta vazia.

Em `Conversa.invoke`, a memória recupera o escopo confirmado antes de interpretar pronomes. O plano tipado define serviço, aplicação, ambiente, intenções e período. O roteador por regras restringe as ferramentas oferecidas; no modo real, o modelo decide as chamadas dentro desse conjunto. A proteção confere intenção e argumentos antes de executar a fonte.

| Situação | Comportamento implementado |
|---|---|
| Continuação com “dele” | Reaproveita o serviço confirmado na mesma sessão. |
| Nova conversa | Pede identificação do serviço quando falta contexto. |
| Troca explícita de serviço | Atualiza o escopo antes da próxima consulta. |
| Chamada idêntica no mesmo turno | Reutiliza coleta concluída e evita observações duplicadas; nova pergunta faz nova leitura. |
| Falha após uma consulta | Preserva observações coletadas e sinaliza a pendência. |

![width=300;caption=Figura 2. Vídeo de 10/11/2026, aproximadamente 13min10s: “e as métricas dele?” mantém auth como alvo. A captura documenta aquele instante, sem afirmar o estado atual do serviço.](docs/imagens/relatorio-20261110/conversa-metricas.png)

RunnableWithMessageHistory utiliza SQLite próprio e guarda respostas resumidas, sem persistir logs completos como histórico conversacional. O escopo estruturado é separado da janela de mensagens, permitindo recuperar entidades mesmo quando o texto mais antigo deixa o contexto.

O caderno “Minhas anotações” é outro fluxo: notas são indexadas, recuperadas e usadas por ConversationChain com buffer ou janela. As respostas são identificadas como não verificadas pelo NLI operacional. A memória vetorial do caderno não equivale à recuperação no executor principal; R3.2 permanece parcial.

<!-- pagina -->

## 4. SQLite e FAISS: consultas distintas

O SQLite de investigações contém campos estruturados. A ferramenta usa SELECT parametrizado por serviço, origem e período, em conexão somente de leitura. A pergunta natural vira consulta tipada; o modelo não escreve SQL arbitrário. O schema legado não possui filtros de ambiente ou aplicação. Registros sem classificação de origem não viram automaticamente incidentes reais.

```sql
SELECT i.id, i.servico, i.sintoma, i.evidencias, i.criado_em
FROM investigacoes i
JOIN investigacoes_origem o ON o.investigacao_id = i.id
WHERE i.servico = ? AND o.origem = ?
ORDER BY i.criado_em DESC, i.id DESC
LIMIT ?;
```

Trecho reduzido de `ferramentas/investigacoes.py`; a implementação completa inclui o período. O banco legado é `data/kubeinsight.db`. Novas anotações de investigação usam `data/investigacoes_usuario/<modo>.db`, com INSERT parametrizado e separação demo/real. Memória de conversa e investigações têm armazenamentos distintos.

O FAISS recupera textos por proximidade vetorial. A ferramenta cria o embedding da pergunta, pesquisa candidatos e aplica o recorte de aplicação, ambiente e ocorrência temporal. O índice histórico existente contém 187 vetores de 1.536 dimensões, com `text-embedding-3-small`. Distância L2 não é probabilidade de relevância ou verdade.

![width=475;caption=Figura 3. Saída real do terminal no vídeo de 10/11/2026, aproximadamente 05min15s: modelo de embeddings, dimensões, quantidade e versão do índice existente.](docs/imagens/relatorio-20261110/faiss-terminal.png)

A geração ativa é indicada por `data/faiss/logs_v2/atual.json`. Cada geração mantém documentos, índice e manifesto com hashes. A atualização reutiliza vetores por hash de conteúdo; o rollback troca a geração ativa. O catálogo preserva o vínculo entre mensagem e ocorrência. Trechos com o mesmo texto podem pertencer a registros diferentes.

Na revisão de 10/11, um SELECT de leitura no banco legado retornou ID 1, serviço worker-email, criado em 27/10/2026. A presença da linha não determina origem real/demo. Consulta e resultado estão no manifesto deste relatório. O vídeo também mostra SELECT da versão SQLite e dos nomes das tabelas em aproximadamente 05min45s.

<!-- pagina -->

## 5. Diagnóstico operacional e rastreabilidade

`investigar_pods` reúne estado, prontidão, reinicializações, condições dos containers, eventos e logs retidos. Consulta logs anteriores quando há reinicialização ou estado anterior registrado. Reconfirma o UID do pod ao final e descarta logs/eventos se a identidade não puder ser confirmada.

Sem intervalo explícito, o recorte começa à meia-noite de Brasília. Datas informadas restringem os logs retidos; estado e eventos continuam sendo observações atuais. Há limites de 45 segundos por investigação, cinco pods, cinco containers por pod e vinte eventos por pod; até 64 MiB por log e 128 MiB no conjunto. Falhas, limites e cobertura incompleta ficam visíveis.

Uma validação real arquivada de 30/10/2026 leu aproximadamente 45,3 MB e analisou 321.473 linhas, identificando dez linhas com marcadores. Fonte: `artifacts/validacao-logs-api-real.json`. Essas contagens não representam dez incidentes nem todo o histórico do serviço.

![width=320;caption=Figura 4. Histórico do auth e detalhes da ocorrência no vídeo de 10/11/2026, aproximadamente 12min30s. A tela preserva mensagem original, ID, ambiente, horário e texto da exceção.](docs/imagens/relatorio-20261110/historico-excecao.png)

Marcadores como Error, ERR, Fatal e exceção declarada são identificados por regras em `dominio/sinais_logs.py`. O contexto exibido é uma seleção da leitura; suas linhas não equivalem ao total analisado. O NLI não é o detector desses marcadores. Logs rotacionados, pods removidos e arquivos internos não são recuperados por essa API.

No histórico, exceção, stack trace e contexto da requisição são ligados à mesma ocorrência. Limites de tamanho são explicitados. Máscaras de credenciais comuns reduzem exposição, mas não garantem anonimização completa. A consulta geral cobre apenas serviços cadastrados na conexão configurada, com orçamento e serviços não verificados sinalizados.

<!-- pagina -->

## 6. NLI: suporte estimado e limites

O NLI entra após as consultas e a seleção estruturada de evidências. A síntese seleciona `fonte_id` e `campo_id`; Python constrói afirmações e referências a partir dos campos existentes. Antes do NLI, são conferidos integridade, fonte e coerência do mesmo atributo, entidade, escopo e momento. Valores conflitantes e duplicatas são bloqueados por regras próprias.

O verificador usa `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli`, localmente em CPU, com modelo/tokenizer na revisão `8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c`. Os rótulos são lidos da configuração. A política exige `entailment >= 0,90` e `contradiction <= 0,05`. Neutralidade significa evidência insuficiente. Softmax não é probabilidade calibrada de verdade.

| Exemplo controlado | Classe principal e escore | Aprovação |
|---|---|---|
| Evidência e afirmação: pod observado na fase Running. | Suporte: 0,9987 | Sim |
| Evidência: pod pronto. Afirmação: pod não está pronto. | Contradição: 0,9996 | Não |
| Evidência: CPU de 250 milicores. Afirmação: causa foi falta de memória. | Neutralidade: 0,9986 | Não |

Reexecução local de 10/11/2026: 6 pares de calibração e 12 de teste, sintéticos e em português. O teste manteve 10/12 classificações corretas. Os limiares aprovaram quatro positivos e bloquearam oito negativos: 0/8 falsos suportes e 0/4 falsos bloqueios neste conjunto, sem equivaler a 100% de acerto das três classes.

| Rótulo esperado / predito | Suporte | Neutro | Contradição |
|---|---:|---:|---:|
| Suporte | 4 | 0 | 0 |
| Neutro | 1 | 2 | 1 |
| Contradição | 0 | 0 | 4 |

Os dois erros foram em exemplos neutros. “Running” para “aplicação totalmente saudável” foi classificado como contradição; “zero investigações” para “serviço sem erros” teve suporte como classe mais provável, mas ficou abaixo do limiar e foi bloqueado. Os rótulos de desenvolvimento precisam revisão independente.

A checagem usa formulações controladas, frequentemente próximas à premissa. Não valida texto livre completo, relevância geral, causa ou saúde da aplicação. O par é contado antes da inferência, com teto de 512 tokens e sem truncamento silencioso. NLI indisponível mantém a análise inconclusiva e os dados diretos acessíveis.

Fonte: `artifacts/nli-relatorio-20261110.json`. A avaliação é acessível em Opções avançadas, Avaliações e rubricas, Avaliar NLI local. A revisão documental não converte R5.1 em critério integralmente atendido.

<!-- pagina -->

## 7. Testes e comparação de recuperação

O último relatório offline disponível registra 281 testes, zero falhas, zero erros e zero ignorados, executados em 04/11/2026 às 22h11 de Brasília. A revisão de 10/11 não é nova execução dessa suíte. Os testes cobrem contratos, escopo, sessão, SQL, índice, diagnóstico, interface e avaliações com fontes/modelos simulados; não medem a precisão geral do LLM real.

| Camada de evidência | Resultado registrado | Interpretação |
|---|---|---|
| Regressões offline | 281 testes, sem falhas/erros | Comportamentos e controles; registro de 04/11. |
| NLI local, 10/11 | 10/12 rótulos corretos | Classificação em conjunto pequeno e sintético. |
| Fluxo real histórico, 28/10 | Dois turnos com API, FAISS, SQLite e NLI | Integração daquela execução, sem atribuição automática à versão final. |
| Vídeo, 10/11 | auth, histórico e continuação com métricas | Evidência visual do comportamento registrado. |

A comparação adversarial histórica contém cinco casos e usa NLI simulado sempre favorável: a versão original aceitou 4/4 negativos e a política corrigida aceitou 0/4. Houve 0/1 falso bloqueio nas duas versões. Isso demonstra controles determinísticos, sem medir melhoria do classificador real.

### Ranking vetorial e mensagens por ocorrência

Na comparação histórica, a mensagem “Invalid salt” ficou fora do top-3 das duas perguntas. A reescrita isolada não resolveu o caso. O método atual prioriza a mensagem vinculada à ocorrência dos candidatos vetoriais, preservando separadamente a ordenação vetorial e as distâncias dos próprios trechos.

| Consulta | Alvo no top-3 vetorial | Alvo no ranking final | Expansão do top-1 vetorial |
|---|---|---|---|
| Original, cotidiana | Não | Sim, posição 2 | Não encontrou |
| Reescrita técnica | Não | Sim, posição 1 | Encontrou |

Fonte: `artifacts/recuperacao-comparacao-atual.json`, 04/11/2026 às 22h10 de Brasília. Foram feitas duas consultas remotas de embeddings, preservando o índice. O resultado pertence ao método `mensagens-por-ocorrencia-v1`; os documentos não foram reindexados nessa comparação. O arquivo registra hashes do índice e dos módulos avaliados.

O ganho foi observado em duas perguntas de um caso de autenticação. Não fornece precisão ou recall global, nem transforma distância vetorial em confiança factual. O experimento histórico e a medição atual são evidências distintas.

<!-- pagina -->

## 8. LangSmith: histórico e uso atual

O experimento `kubeinsight-llm-real-d4bb3d6e`, arquivado em 28/10/2026, utilizou OpenAI e NLI reais com ferramentas e conteúdo DUMMY. As métricas pertencem aos seis casos desse dataset, sem representar resultados universais ou reavaliação da versão final após a migração.

| Métrica do experimento histórico | Resultado |
|---|---:|
| Conjunto correto de ferramentas | 6/6 |
| Argumentos corretos | 6/6 |
| Cobertura lexical dos fatos esperados | 6/6 |
| Casos com conclusão proibida | 0/6 |
| Análise disponível | 6/6 |
| Casos com citações íntegras | 6/6 |

O baseline anterior registrou 5/6 conjuntos de ferramentas corretos. Citações íntegras foram 31/31 no experimento corrigido; integridade não equivale a relevância julgada por humano. Fontes: `artifacts/langsmith-status.json` e `artifacts/langsmith-comparacao.json`.

Links: [experimento histórico](https://smith.langchain.com/o/9654b558-a63b-42e0-a383-cbec89abb0ef/projects/p/686aa818-aa72-40ce-af2d-a5b5bdfbddfe) e [projeto de tracing atual](https://smith.langchain.com/o/9654b558-a63b-42e0-a383-cbec89abb0ef/projects/p/645291e1-a869-4570-b6a1-f69291b67a2c). Os exports locais acompanham a análise, independentemente das permissões de acesso aos links.

![width=475;caption=Figura 5. Tracing real exibido no vídeo de 10/11/2026, aproximadamente 1h07min30s: entradas e estado das consultas. Tracing não substitui experimento com gabaritos independentes.](docs/imagens/relatorio-20261110/langsmith-traces.png)

Na aplicação atual, o rastreamento opcional registra conversa e ferramentas. A avaliação automática calcula presença de resposta, cobertura do plano, argumentos no escopo, ferramentas previstas, sucesso das leituras, integridade de citações e média dos escores NLI válidos. Cada métrica tem denominador; valores não aplicáveis ficam vazios.

Um registro de uso real de 10/11, às 18h12 de Brasília, aponta 13/13 leituras concluídas na consulta geral e envio registrado como “enviado”. NLI e citações não eram aplicáveis ao panorama determinístico. São métricas operacionais daquela consulta, sem avaliar interpretação autônoma ou qualidade semântica livre.

Perguntas coletadas para datasets de uso não têm gabaritos revisados e ficam em revisão pendente. Com tracing habilitado, entradas e saídas das ferramentas podem ser enviadas ao LangSmith, incluindo dados reais; o experimento DUMMY tinha outro escopo. R5.6 permanece parcial: falta o benchmark final ligado ao código/dataset e a referências independentes.

<!-- pagina -->

## 9. Matriz dos 29 critérios

Síntese conferida com `docs/enunciado.txt` e `docs/rubricas.json`: 23 critérios com implementação ou evidência identificada e seis parciais. “Atendido” é o estado técnico local registrado, sujeito aos limites das evidências e à avaliação do professor. A revisão do relatório não altera esses estados.

<!-- tabela-compacta -->
| ID | Critério | Estado |
|---|---|---|
| R1.1 | Anatomia, arquitetura cognitiva, tipo e maturidade | Atendido |
| R1.2 | Planejamento e memória aumentada | Atendido |
| R1.3 | PromptTemplate e ChatPromptTemplate | Atendido |
| R1.4 | Parser estruturado JSON e erro | Parcial |
| R1.5 | invoke, batch, stream e @chain | Atendido |
| R1.6 | LCEL e composição imperativa | Parcial |
| R2.1 | Comparação de orquestradores | Atendido |
| R2.2 | Ferramentas, memória e ReAct initialize_agent | Atendido |
| R2.3 | Sequencial, paralelo e RouterChain | Atendido |
| R2.4 | API externa real por function calling | Atendido |
| R2.5 | PTCF, few-shot e decomposição observável | Parcial |
| R2.6 | Parsers, memória, FAISS e callbacks | Atendido |
| R3.1 | CoALA, memória curta e longa | Atendido |
| R3.2 | Janela e busca vetorial | Parcial |
| R3.3 | Duas ferramentas especializadas de memória | Atendido |
| R3.4 | Chatbot com ConversationBufferMemory | Atendido |
| R3.5 | Intenção e extração de entidades | Atendido |
| R3.6 | Conversa real multi-turno e decomposição | Atendido |
| R4.1 | Ferramentas hardcoded versus semânticas | Atendido |
| R4.2 | APIs internas e externas no domínio | Atendido |
| R4.3 | Text-to-query controlado | Atendido |
| R4.4 | Agente recuperador FAISS existente | Atendido |
| R4.5 | Falha real de recuperação e correção | Atendido |
| R5.1 | Consistência factual e coerência | Parcial |
| R5.2 | Agente único RAG, SQL e API sob executor | Atendido |
| R5.3 | create_openai_tools_agent e AgentExecutor | Atendido |
| R5.4 | RunnableWithMessageHistory | Atendido |
| R5.5 | Streamlit com agente completo | Atendido |
| R5.6 | LangSmith: qualidade e trajetória | Parcial |

O mapa completo relaciona cada item à redação oficial, área, implementação, instrução de teste e justificativa. A associação de um comentário no código a uma rubrica não é prova de atendimento. Comparações de frameworks e ferramentas especializadas de memória são documentais, sem alegação de adoção ou benchmark.

<!-- pagina -->

## 10. Lacunas e melhorias propostas

A aplicação reúne agente e experimentos em uma interface, mas preserva lacunas concretas. Alterar arquivos ou a redação do relatório não equivale a completar as demonstrações abaixo.

| Critério parcial | Próxima evidência necessária |
|---|---|
| R1.4 - parser JSON | Executar a chain inicial completa prompt, LLM e parser JSON, com saída válida e erro tratado. O plano atual é produzido por regras. |
| R1.6 - LCEL e imperativo | Executar os mesmos componentes prompt/modelo/parser nos dois estilos e comparar entradas/resultados. A equivalência atual cobre extração tipada. |
| R2.5 - few-shot e planejamento | Avaliar exemplos entrada, ação e resultado, com decisões e justificativas resumidas para ambiguidades. Exemplos de instrução não são evidências. |
| R3.2 - memória vetorial | Recuperar e atualizar memórias relevantes no executor principal. A busca vetorial demonstrada está no caderno auxiliar. |
| R5.1 - consistência factual | Avaliar a resposta publicada contra evidências em casos representativos, com revisão independente. NLI de campos não cobre a resposta livre inteira. |
| R5.6 - avaliação final | Reavaliar a versão final no LangSmith e ligar resultados aos hashes do código/dataset, com referências independentes. Tracing não substitui o benchmark. |

A operação cobre serviços cadastrados, contexto/namespace configurados e logs retidos pela API. Excesso de volume, tempo ou falta de permissão produz resultado parcial. Não há diagnóstico causal garantido ou correção automática. Uma base centralizada de logs ampliaria o acesso após rotação ou remoção de pods.

Relevância temática e classificação factual precisam de avaliação mais ampla. Cutoff ou reranker devem ser medidos com gabaritos antes da adoção; distância FAISS não é confiança. Na memória, separar episódio, hipótese e fato evita transformar uma resposta anterior em verdade confirmada.

A coerência implementada bloqueia valores conflitantes do mesmo campo, entidade e momento, sem provar coerência lógica geral. Custos só devem ser informados com uso e preços documentados. As melhorias propostas são trabalho futuro, sem resultados atribuídos antecipadamente.

<!-- pagina -->

## 11. Reprodução, uso diário e entrega

O professor pode reproduzir os fluxos DUMMY sem cluster ou contas externas. Use Python 3.12. Em instalação nova, crie a `.venv` e instale as dependências fixadas. Essas versões pertencem ao ambiente do projeto, sem alegação de serem as mais recentes.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-ui.txt
.\scripts\iniciar.ps1 -Modo demo -Web
```

O NLI exige modelo/tokenizer no cache; a configuração padrão não baixa pesos implicitamente. Se indisponível, os fatos DUMMY continuam acessíveis com análise inconclusiva. Para a CLI de demonstração sem NLI:

```powershell
.\scripts\iniciar.ps1 -Modo demo -SemNLI
```

No uso real, configure localmente as chaves e filtros de `.env.example`, kubeconfig, acesso ao metrics-server, índice e fontes. Preserve um `.env` existente. APIs e embeddings podem gerar cobrança. Inicialização:

```powershell
.\scripts\iniciar.ps1 -Modo real -Web
```

Para demonstrar, consulte pods e histórico do auth em Homolog, continue com “e as métricas dele?” e repita o pronome em nova conversa. Em Opções avançadas, compare executores e abra a auditoria. “Várias consultas” expõe batch/stream; “Minhas anotações” demonstra persistência e versões; “Busca e índice” apresenta a recuperação; “Avaliações e rubricas” expõe casos e limites.

```powershell
.\.venv\Scripts\python.exe scripts\testar.py
.\.venv\Scripts\python.exe -m sqlite3 data/kubeinsight.db `
    "SELECT id, servico, criado_em FROM investigacoes LIMIT 5;"
```

O SELECT exige banco existente. O teste usa fontes simuladas e grava resultado próprio. Este PDF é gerado por `scripts/gerar_pdf.py`, com ReportLab/pypdf de `requirements-relatorio.txt` ou runtime de documentos. Imagens estão em `docs/imagens/relatorio-20261110/`.

A entrega reúne código, scripts, datasets, instruções, PDF, registro de avaliação e vídeo, conforme o enunciado. O vídeo exige interação real, chamada de ferramenta incluindo API externa, memória entre turnos, tela e webcam. A gravação de 10/11 demonstra interação e memória; a revisão identificou ausência de webcam. Não há evidência de dispensa ou confirmação de envio ao professor. Credenciais e ambientes virtuais não integram o pacote de código.

<!-- pagina -->

## 12. Evidências, fontes e conclusão

Revisão de 10/11/2026. Horários de exposição são de Brasília; arquivos podem registrar UTC. Resultados históricos conservam suas datas. A revisão não fez chamadas pagas, publicação de benchmark, alteração no cluster ou submissão acadêmica. Houve reexecução local do NLI e SELECT de leitura, além de inspeção das evidências existentes.

| Evidência local | Uso no relatório |
|---|---|
| docs/enunciado.txt; docs/rubricas.json | Requisitos e estados técnicos dos 29 critérios. |
| artifacts/testes-offline.json | 281 regressões registradas em 04/11, sem falhas/erros. |
| artifacts/nli-relatorio-20261110.json | Escores e matriz da reexecução local do NLI. |
| artifacts/recuperacao-comparacao-atual.json | Ranking e expansão medidos em 04/11. |
| artifacts/langsmith-status.json | Experimento histórico com seis casos DUMMY. |
| artifacts/fluxo-real.json | Integração histórica de dois turnos em 28/10. |
| artifacts/validacao-logs-api-real.json | Leitura operacional real arquivada em 30/10. |
| data/avaliacoes/ | Métricas de uso, denominadores e estado de envio. |
| artifacts/relatorio-evidencias-20261110.json | Hashes do código/fontes, SELECT e origem das figuras. |

As figuras 2 a 5 são recortes da gravação `2026-11-10 16-59-59.mp4`, fornecida pelo autor; a figura 1 é um diagrama da implementação. As legendas identificam instantes aproximados; o manifesto registra recortes e fontes. O hash do código identifica o snapshot inspecionado, sem associar retrospectivamente os testes de 04/11 ao código de 10/11.

### Referências técnicas

- [LangChain - create_openai_tools_agent](https://reference.langchain.com/python/langchain-classic/agents/openai_tools/base/create_openai_tools_agent): executor adotado.
- [LangChain - RouterChain](https://reference.langchain.com/python/langchain-classic/chains/router/base/RouterChain): roteamento explícito.
- [LangSmith - Client.evaluate](https://reference.langchain.com/python/langsmith/client/Client/evaluate): datasets e experimentos.
- [Modelo mDeBERTa NLI](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli): modelo com revisão fixada.
- [LangGraph - persistência](https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/persistence.mdx) e [Semantic Kernel](https://learn.microsoft.com/en-us/semantic-kernel/overview): alternativas discutidas documentalmente.
- [Mem0 - conceitos](https://github.com/mem0ai/mem0/blob/main/docs/core-concepts/how-it-works.mdx) e [Zep - conceitos v2](https://help.getzep.com/v2/concepts): comparação sem adoção ou benchmark.

### Conclusão

O KubeInsight AI integra consultas e evidências em uma aplicação reproduzível, com memória de sessão, fontes controladas e verificação explícita. As medições mostram comportamentos e melhorias em recortes definidos. O trabalho permanece com seis critérios parciais e limitações de domínio documentadas; sua validação acadêmica cabe ao professor.
