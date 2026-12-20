# Infraestrutura e avaliação do supervisor

## Serviço operacional local com Kubernetes de homologação

O [serviço](../../scripts/operacao_homolog.py) roda em processo independente no computador
do operador. O cliente Kubernetes usa explicitamente o contexto autorizado de homologação
e o namespace default. A API só aceita consultas de pods e métricas para três aliases.
O cliente troca nomes de pods e contêineres antes da chamada ao modelo. A aplicação
usa GPT-4o-mini e NLI local, com entradas e saídas ocultas no LangSmith.

Para reproduzir no computador autorizado, use a .venv com requirements-producao.txt,
o modelo NLI já armazenado localmente, o kubeconfig e as variáveis de conexão do .env.
O processo exige OPENAI_API_KEY, LANGSMITH_API_KEY, LANGSMITH_WORKSPACE_ID,
KUBEINSIGHT_CONTEXT e KUBEINSIGHT_NAMESPACE. Para avaliação sem acessos, use
scripts/defesa_langgraph.py com o ambiente fictício.

Se o serviço estiver parado, inicie em um terminal na raiz com
`.\.venv\Scripts\python.exe scripts/operacao_homolog.py servir`.
Em outro terminal, use os comandos abaixo. A consulta consome tokens. O comando de
saúde verifica o processo, sem consultar o cluster ou chamar o modelo.

```powershell
.\.venv\Scripts\python.exe scripts/operacao_homolog.py saude
.\.venv\Scripts\python.exe scripts/operacao_homolog.py servico-a
.\.venv\Scripts\python.exe scripts/operacao_homolog.py encerrar
```

O cliente lê automaticamente o token efêmero em .venv/operacao.token. Mantenha
esse arquivo privado. O serviço escuta apenas em 127.0.0.1 na porta 8765 e não
reinicia automaticamente com o Windows. Os dados de sessão são temporários.
O [registro de operação](../../artifacts/operacao-homolog.json) documenta o teste HTTP,
os bloqueios de acesso e o trace da consulta. Os incidentes das avaliações anteriores
precedem essa implantação. A comprovação de um incidente de produção continua parcial.

## O que foi executado

Em 14/12/2026, a [API LangServe](../../src/kubeinsight/infraestrutura/api.py) foi exercitada via HTTP
em loopback. Ela aceita somente os cinco identificadores do [dataset](../../evaluation/multiagente.json).
Cada chamada cria uma sessão descartável em modo DUMMY. A aprovação do caso de revisão é simulada.
A [evidência de aprovação humana](../../artifacts/checkpoint-humano-dummy.json) pertence à execução interativa.

Em PowerShell com Python 3.12 e ambiente virtual ativo, na raiz do repositório, execute

```powershell
python -m pip install -r requirements-producao.txt
python scripts/avaliar_multiagente.py
python scripts/pgvector.py --validar-docker
```

O avaliador inicia e encerra o Uvicorn em uma porta local livre. Para manter a API DUMMY ativa,
execute em um terminal separado

```powershell
$env:LANGSMITH_TRACING = "false"
python -m uvicorn kubeinsight.infraestrutura.api:app --app-dir src --host 127.0.0.1 --port 8010
```

Em outro terminal, envie uma consulta

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8010/supervisor/invoke -ContentType application/json -Body '{"input":{"id":"mista"}}'
```

O serviço é uma fatia de avaliação sem autenticação de rede. Mantenha o acesso local.
O modelo e as ferramentas são fictícios, inclusive ao executar o experimento externo.

## Resultados e critérios

Os [cinco casos](../../artifacts/multiagente-local.json) obtiveram 1,0 em cada dimensão.
As saídas incluem o identificador LangServe e a latência de cada requisição, incluindo a partida a frio.
O campo run_id fica nulo no modo local. Todos os diagnósticos ficaram inconclusivos com NLI desligado.

| Dimensão | Regra | Limitação |
|---|---|---|
| Resposta | Presença do fato esperado e ausência de pendências. Na revisão, exigir ressalva causal | Correspondência lexical não garante correção semântica |
| Passo | Fração de referências com ferramenta atribuída ao especialista e serviço ou aplicação corretos | Não avalia todos os argumentos temporais |
| Trajetória | Rota dos agentes, contagem de ferramentas, ações do auditor e falhas esperadas | As leituras independentes podem mudar de ordem |

Os [testes negativos](../../tests/test_avaliacao_multiagente.py) alteram a resposta, o serviço e
a presença do auditor separadamente. A API recusa campos extras e identificadores desconhecidos.

## LangSmith

Preencha LANGSMITH_API_KEY no ambiente local e, se necessário, LANGSMITH_WORKSPACE_ID.
Execute `python scripts/avaliar_multiagente.py --langsmith` para criar ou reutilizar o dataset
identificado por hash, avaliar a API e gravar `artifacts/multiagente-langsmith.json`.
O projeto de tracing é `kubeinsight-supervisor-demo`. Os identificadores das requisições
LangServe permitem correlacionar as execuções HTTP com o experimento.

Em 15/12/2026, após configurar o novo token pessoal e o workspace, o
[experimento original](https://smith.langchain.com/o/9654b558-a63b-42e0-a383-cbec89abb0ef/datasets/9c848bcc-473e-4551-98c4-fe39e4d9134c/compare?selectedSessions=ec378526-b4ba-495c-847f-b8557dfab4be)
recebeu nota 1 em cada uma das três dimensões dos cinco casos DUMMY.
A consulta ao LangSmith por trace_id igual ao langserve_id de cada caso encontrou
[218 execuções](../../artifacts/traces-anteriores.json) nos cinco traces, sem status de erro.
O acesso ao experimento exige permissão no workspace. A consulta a kubeinsight-app
não retornou incidentes. Para fechar 4.6, documentar o ID do trace real,
o nó que falhou, o efeito na resposta, a alteração, o teste de regressão e a nova execução.
A falha simulada de pods e o bloqueio de acesso não demonstram esse critério.

## Incidente de janela temporal

Para distinguir os ambientes, a [verificação em homologação](../../artifacts/homologacao-sanitizada.json)
usou o supervisor local com GPT-4o-mini e mDeBERTa, consultando pods e métricas de dois
serviços do Kubernetes em modo de leitura. Os identificadores foram substituídos antes
das chamadas ao modelo. Os dois traces somaram 92 execuções com sucesso e campos de
entrada e saída ocultos. Não houve leitura de logs nem reprodução do incidente nessa etapa.

[Antes](https://smith.langchain.com/o/9654b558-a63b-42e0-a383-cbec89abb0ef/projects/p/2da9616d-98e5-47f2-adab-5f9e82f67a5c/r/18ea6cac-27df-46da-8e27-82beb0131caf?trace_id=18ea6cac-27df-46da-8e27-82beb0131caf&start_time=2026-12-15T08:47:49.828038) e [depois](https://smith.langchain.com/o/9654b558-a63b-42e0-a383-cbec89abb0ef/projects/p/2da9616d-98e5-47f2-adab-5f9e82f67a5c/r/21cf1a0e-cc52-4fe1-a82f-266c29c59d3a?trace_id=21cf1a0e-cc52-4fe1-a82f-266c29c59d3a&start_time=2026-12-18T00:08:54.830732). O [comparativo](../../artifacts/incidente-janela.json) preserva os trechos
retornados pelo LangSmith para o mesmo caso revisao. O HTTP terminou com sucesso,
mas a resposta misturou uma amostra de dezembro de 2025 com uma janela de dezembro de 2026.
A ferramenta investigar_pods em academia/demo.py aplicava o filtro somente a intervalos
explícitos. A janela diária agora usa o início de Brasília e o instante da coleta como fim.
A amostra fixa permanece intacta na origem. O filtro abrange logs atuais e anteriores.

A regressão test_janela_padrao_da_investigacao falhou antes da correção em duas datas.
Execute `python scripts/testar.py --langgraph` para conferir os limites de meia-noite.
O avaliador de revisão agora confronta o horário mínimo da amostra com o início declarado
ou verifica a indicação de amostra vazia. O [novo experimento](../../artifacts/multiagente-langsmith.json)
preservou as 15 notas máximas. A análise semântica permanece inconclusiva com NLI desativado.
A falha foi descoberta ao inspecionar o trace da API LangServe em loopback com ferramentas
DUMMY. O registro comprova o defeito e a correção nesse ambiente. A operação em produção
continua sem comprovação.

## Supabase e PGVector

### Validação do recorte antes da busca

Em 15/12/2026, três dos seis [testes adicionais](../../tests/test_pgvector_recorte.py)
falharam na primeira execução local. Uma data inexistente e um fim de período
malformado geravam ValueError. Uma aplicação composta por espaços chegava ao
modelo de embeddings. A ferramenta passou a devolver `recorte_invalido` nesses
casos. Os seis testes conferem que nenhuma busca nem geração de vetor ocorre
para entradas inválidas, incluindo pergunta vazia, falta de fuso e intervalo
invertido. A descoberta foi local e não atende ao requisito 4.6.

### Ensaios de integração

Em 15/12/2026, o [ensaio hospedado](../../artifacts/supabase-hospedado.json) confirmou
PostgreSQL 17.12, pgvector 0.8.2 e TLS. Para reproduzir em um projeto de teste autorizado,
execute `python scripts/pgvector.py --validar-supabase-dummy`. O comando cria o esquema
privado e a tabela se ausentes e grava três registros sintéticos em teste-v2/dummy.
Após duas importações, a ferramenta retornou 1 e 2 para auth em Homolog e apenas
2-Homolog a partir de 03/01/2026 UTC. O ensaio usa vetores fixos e preserva a
configuração padrão da aplicação. Esse ensaio antecedeu a correção do acesso ao LangSmith.


O [teste Docker](../../artifacts/pgvector-local.json) usou PostgreSQL 16, três vetores DUMMY,
duas importações idempotentes e novas conexões para cada busca. O trecho mais próximo de
outra aplicação foi excluído. A restrição de data retornou apenas a referência 2-Homolog.
O contêiner temporário foi encerrado. Este teste não utilizou o Supabase hospedado.

O comando `python scripts/pgvector.py --validar-supabase-local` repetiu o teste com
[PostgreSQL 17.6 e pgvector 0.8.2](../../artifacts/supabase-local.json) em Docker local.
Para verificar a conexão hospedada após configurar `SUPABASE_DB_URL`, execute
`python scripts/pgvector.py --verificar-conexao` em modo de leitura.

Para o ambiente externo, configure SUPABASE_DB_URL no arquivo local .env com a conexão
PostgreSQL e o certificado raiz por sslrootcert. O adaptador exige verify-full fora de localhost.
Use uma geração v2 previamente revisada para envio. A importação copia textos, referências e
vetores existentes para o schema kubeinsight. Não gere embeddings novos para os documentos.

```powershell
python scripts/pgvector.py --importar-v2 CAMINHO_DO_INDICE_V2
```

A conta de importação precisa criar a extensão vector, se ausente, o schema e a tabela.
Guarde os valores de KUBEINSIGHT_PG_GENERATION e KUBEINSIGHT_EMBEDDING_MODEL impressos
pelo importador. Para consulta, use uma conta de leitura com USAGE no schema e SELECT na
tabela kubeinsight.trechos, defina KUBEINSIGHT_VECTOR_STORE=pgvector e reinicie o aplicativo
em modo real. A pergunta usa o modelo de embeddings configurado. O padrão continua FAISS.
A busca PGVector usa distância L2 exata com filtros e limite de oito trechos. Não reproduz
o reranking específico do FAISS. Falta comparar recuperação, custo e latência no corpus real.
