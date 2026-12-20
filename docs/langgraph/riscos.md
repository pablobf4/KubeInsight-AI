# Governança do supervisor

## Decisão exercitada em 14/12/2026

O operador solicitou uma investigação do serviço auth em Homolog. A sessão pausou antes de
acessar as ferramentas. O operador escolheu aprovar os logs DUMMY na conversa com o assistente.
Outro processo retomou o checkpoint com essa decisão. A [evidência](../../artifacts/checkpoint-humano-dummy.json)
contém a identificação da pausa, o horário UTC, a execução, a trajetória e os eventos.
O auditor diferenciou CrashLoopBackOff atual de OOMKilled anterior. A causa permaneceu
inconclusiva. O modelo, o cluster e os logs eram simulados, com NLI desligado.

Para repetir no Streamlit, escolha LangGraph (Supervisor) nas opções avançadas, peça
“Investigue o pod do auth em Homolog” e examine os campos de autorização. A edição
**Consultar somente os pods** substitui o diagnóstico por uma consulta de estado do
serviço. A opção é omitida quando o pedido identifica um pod específico ou vários serviços.
Rejeitar encerra o pedido antes de chamar as ferramentas.

Na CLI, com o ambiente da [segunda entrega](plano.md) ativo, use uma sessão nova.

```powershell
$env:PYTHONPATH = "src"
$env:LANGSMITH_TRACING = "false"
$env:KUBEINSIGHT_AGENT = "supervisor"
$s = [guid]::NewGuid().ToString()
python -m kubeinsight --modo demo --sem-nli --sessao $s
```

Digite a mesma pergunta e escolha uma das ações oferecidas. Em modo não interativo, use
`--json --pergunta "Investigue o pod do auth em Homolog"` e retome na mesma sessão
substituindo esses argumentos por `--json --checkpoint ID --decisao aprovar`.
O JSON final sai em stdout. Eventos de progresso e avisos das bibliotecas usam stderr.
O [script de regressão](../../scripts/demonstrar_supervisor.py) usa uma aprovação simulada separada.

## Cooperação e limites

O [adaptador local](../../src/kubeinsight/grafos/a2a.py) adota as convenções de
[A2A 0.3](https://a2a-protocol.org/v0.3.0/specification/). O supervisor compara as habilidades
do cartão com as leituras solicitadas. Uma mensagem estruturada é enviada a um executor
em outra thread. Cada tarefa tem identificador próprio, contexto comum à investigação
e estados submitted, working e completed ou failed. O artefato devolve referências às
observações. O supervisor aguarda o resultado antes de prosseguir. A entrega de uma observação
de erro também pode concluir o transporte. O auditor verifica o sucesso da leitura separadamente.
O endereço local não é um endpoint de rede. Não há interoperabilidade HTTP certificada.

O ACP econômico não se aplica ao fluxo atual. Delegar a consulta de métricas não negocia
preço, pedido ou pagamento entre agentes. O custo de uma API externa pertence à operação
da aplicação. Se um especialista puder contratar um diagnóstico pago, será preciso reavaliar
consentimento, limites de gasto e registro da transação antes de permitir a compra.

## Riscos, controles e responsabilidade

| Falha possível | Controle e evidência | Limite e responsável |
|---|---|---|
| Autonomia excessiva na leitura de logs | O supervisor interrompe diagnóstico individual e varredura geral. Mudança de namespace impede a aprovação. | O operador confere o recorte. Estratégias anteriores continuam separadas e não oferecem essa pausa. |
| Uma resposta parcial parece completa | O auditor confere leituras, repete apenas as pendentes uma vez e conserva o estado parcial quando necessário. | A equipe de operação examina as fontes ausentes antes de intervir. |
| Afirmação enganosa sobre a causa | A revisão temporal corrigiu a proposta sobre memória na demonstração. | A regra cobre sinais conhecidos. O mantenedor deve revisar falsos positivos. O parecer não autoriza mudanças no cluster. |
| Mensagens sobrepostas ou aprovação reutilizada | Uma transação SQLite por thread rejeita a segunda execução. Uma pausa devolve o pedido pendente sem executar a nova mensagem. O identificador expirado é recusado. | O chamador deve reenviar a pergunta descartada depois. O mecanismo depende do mesmo diretório local. |
| Exposição de dados ou atribuição indevida | Eventos públicos usam identificadores e sinais reduzidos. Decisões são registradas em data/sessoes/decisoes.jsonl. | O administrador deve restringir os arquivos, definir retenção e autenticar operadores antes da implantação. A chave local não comprova identidade. |

Os [testes](../../tests/test_governanca.py) cobrem a interface, sobreposição, reabertura,
edição, rejeição, troca de namespace, repetição de decisão e correlação das tarefas.
As mensagens privadas de ferramenta continuam fora do parecer compartilhado. A interface
de detalhes pode mostrar evidências ao operador. Ainda é necessário conferir a exposição
de dados nos traces reais antes de habilitar observabilidade externa em produção.
