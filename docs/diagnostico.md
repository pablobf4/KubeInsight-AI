# Diagnóstico, correções e limites

Baseline íntegro em `artifacts/baseline`. A causa descrita é a identificada na
inspeção dos arquivos atuais; relatos anteriores não foram tratados como nova
execução. Testes referidos estão em `tests/test_p0.py` e `test_operacao.py`.

| Problema observado | Causa / evidência | Correção e regressão | Impacto e limite |
|---|---|---|---|
| Pedido de 28-10-2026 a 30-10-2026 consulta só hoje | Datas brasileiras eram ignoradas e a ferramenta fixava início à meia-noite atual | Parser de datas brasileiras/ISO, transporte e proteção do recorte, filtro por timestamp e exibição do intervalo efetivo; ver tests/test_periodos_logs.py | Logs retidos e amostrais; estado/eventos atuais não reconstroem os dias anteriores |
| Pergunta “Existe algum erro nesse pod?” consulta histórico sem mapeamento | A palavra erro ativava histórico e a menção genérica a pod não ativava investigação | Erro/falha/problema em pod direciona a estados, eventos e logs do serviço selecionado ou da sessão; pedidos explícitos de histórico são preservados | Sem nome exato, consulta os pods do serviço; não presume qual pod específico o usuário está vendo |
| 1. ID 123570 associado à senha inválida | Texto livre do modelo; origem real tem e-mail não cadastrado | Seleção de campo + referência tipada; mensagens separadas e ID livre rejeitado; conferência real do registro | Elimina reconstrução livre de ID; não certifica relevância semântica |
| 2. Stack trace genérico une IDs | Deduplicação agrupa referências; expansão podia sugerir vínculo global | Chave composta por ocorrência e mensagem por referência da origem; teste g/a/b | Expansão preservada, sem propagar a mensagem de um chunk a outro |
| 3. Hash como registro | Contrato permitia texto livre | fonte/campo fechados; hash inexistente bloqueado antes do NLI | Hashs completos continuam na auditoria |
| 4. Ferramentas antigas/novas na sessão | Imports/reloads após executor nos notebooks | Imports canônicos antes da construção; nenhum reload/pip em célula; sete kernels limpos | Sessões antigas precisam ser reiniciadas |
| 5. Mensagem parcial/marcador interno | Split por marcador ou parágrafo | Marcador ancorado em linha, múltiplos parágrafos; catálogo exato de origem | Chunk v1 sem origem só é fragmento; não se adivinha texto ausente |
| 6. Schema inválido | Geração e parser frágeis | json_schema strict, include_raw, schema fechado; recusa/length/parsing/timeout testados offline | Contrato remoto atual ainda depende de execução OpenAI |
| 7. Cabeçalho como prova | Premissa misturava aviso com fato | Catálogo de campos citáveis sem avisos; campo inexistente bloqueia | Avisos ficam fora da evidência factual |
| 8. JSON pontuado reconstruído | Modelo copiava string quase igual | Python renderiza original; trecho livre não é aceito no schema | Não há aproximação textual irrestrita |
| 9. Capitalização/aviso copiado | Exigia paráfrase literal produzida pelo modelo | Seleção de campo exato, texto fornecido em Python | Menor expressividade, menos erro de transcrição |
| 10. Par de ~700 tokens | Tokenização do par antes do teste de limite | Conta componentes+especiais antes dos tensores; reais 511/512/513 e teste offline | Sem truncamento/janelas implícitas; contexto necessário longo fica inconclusivo |
| 11. Pouca utilidade / nenhum fato | Premissas longas e bloqueio opaco | Campos pequenos de pods, métricas, mensagens, nível, HTTP e contagem; fatos diretos sempre visíveis | Seleção por modelo ainda requer cobertura semântica real |
| 12. “Monitorar garante saúde” | Sugestão livre | Sugestões categóricas com templates; texto livre rejeitado | Próximas verificações não são soluções confirmadas |
| 13. Neutro classificado como contradição | Comportamento real do NLI, reproduzido | Dataset 3 classes, matriz de confusão e limiares congelados; saúde não é campo aceito | Não foi “corrigido” mudando o rótulo arbitrariamente; adequação/calibração pendentes |
| 14. Revisão main | Default mutável | Commit imutável para tokenizer/modelo e rótulos da configuração | Carregamento CPU real comprovado; GPU não testada |
| 15. Ambiente null sem conferir entrada | Execuções diferentes podiam ser confundidas | run_id, consulta tipada, guardas e trajetória da mesma execução | Sem inferência contexto→ambiente; SQLite legado não filtra ambiente |
| 16. except genérico gera diagnóstico vazio | Geração/validação agrupadas | Erros por etapa e motivo; falha após ferramenta preserva observações | Catch externo só sanitiza tipo e mantém inconclusão, nunca sucesso falso |

Outros limites: filtro lexical temático é conservador, pode bloquear paráfrases;
comparação FAISS top-3 real ainda requer embeddings de consulta. Bloqueio correto
não é toda a qualidade. O relatório separa falsos suportes, falsos bloqueios,
classificação por classe, cobertura e falhas técnicas.

A suíte completa e a comparação adversarial registram contagens em `artifacts`.
O baseline comparativo usa NLI simulado sempre favorável para testar a política
determinística, não para fabricar um ganho de qualidade do modelo real.
