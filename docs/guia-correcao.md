# Guia de correção da aplicação integrada

Inicie `.\scripts\iniciar.ps1 -Modo demo -Web`. O professor pode executar
as demonstrações na mesma aplicação e localizar todos os critérios em
**Opções avançadas → Avaliações e rubricas**. O código está organizado para uso diário e estudo.

## Roteiro executável

1. **Conversar:** consulte “pods, métricas, erros e investigações do auth em Homolog”.
   Ative os detalhes da resposta e abra a auditoria: confira rota, executor, ferramentas, argumentos e validação.
2. Continue com “e as métricas dele?”. Abra Nova conversa e repita a pergunta;
   sem contexto, deve haver esclarecimento.
3. Ative Opções avançadas e escolha ReAct em Estratégia de execução. Repita a consulta combinada. As ferramentas
   protegidas e os controles de publicação são os mesmos.
4. **Várias consultas:** envie duas perguntas e escolha Receber os resultados juntos (batch). Repita com
   stream; o fluxo apresenta consultas concluídas, sem publicar rascunhos.
5. Com Opções avançadas ativadas, em Planejar e validar uma consulta, compare LCEL e composição imperativa
   com @chain. Valide o JSON e informe texto inválido para observar o erro tratado.
6. **Minhas anotações:** salve duas anotações, converse duas vezes e, nas opções avançadas, alterne
   Buffer persistido, Janela curta e Referências por busca vetorial. Confira
   referências e quantidade de mensagens no contexto.
7. Salve as mesmas notas novamente: zero vetores novos e a mesma versão.
   Acrescente outra nota e recupere a versão anterior em Recuperar uma versão das anotações.
8. Em Anotar uma investigação, salve registros de dois serviços
   e consulte um por linguagem natural. O filtro vira SELECT parametrizado.
   Esses registros não alteram o banco legado e não possuem coluna de ambiente.
9. Em **Opções avançadas → Busca e índice**, inspecione o índice histórico existente e reproduza
   a expansão local. No modo real, compare consultas com embeddings. Sem índice
   instalado, a indisponibilidade é explícita.
10. **Avaliações e rubricas:** execute os seis casos e inspecione métricas,
    cobertura e trajetórias. Execute NLI local quando o modelo estiver em cache.
    Abra evidências anteriores para distinguir o que foi reexecutado.
11. Selecione cada critério no mapa, leia como testar e abra sua implementação
    ou fundamentação. A comparação de orquestradores e ferramentas de memória
    é documental; não é tratada como benchmark executado.

## Evidências e escopo

`docs/mapa-aplicacao.json` liga as 29 rubricas às áreas, funções e instruções
de teste. `docs/rubricas.json` foi conferido com o enunciado integral e registra
23 itens com evidência e 6 parciais. Os testes atuais são registrados separadamente, sem
atribuir resultados remotos anteriores à implementação nova.

No modo demo, vetores lexicais, modelos e ferramentas DUMMY estão identificados.
No modo real, as chamadas usam contas e APIs configuradas. O rastreamento do chat
é configurado por `LANGSMITH_TRACING` e envia entradas, saídas e ferramentas ao
LangSmith quando habilitado. A avaliação externa usa o dataset DUMMY pelo
script `scripts/avaliar_langsmith.py`. Abrir uma evidência não publica nem
reexecuta o experimento.

O NLI continua experimental; as seis lacunas estão em [auditoria-rubricas.md](auditoria-rubricas.md). Sem verificador disponível,
a análise pode ser inconclusiva e os fatos diretos continuam acessíveis.
Running/Ready não comprovam login funcional; histórico não comprova falha atual.

## Material anterior e entrega

Notebooks, executor Jupyter e backups duplicados foram retirados da estrutura
ativa. O baseline necessário às comparações e as evidências externas anteriores
permanecem em `artifacts/`. As remoções estão em `artifacts/limpeza-aplicacao.json`.

O PDF foi revisado em 10/11/2026 e sobrescrito no caminho original. A fonte está
em `docs/relatorio-tecnico.md`; a revisão preserva as seis rubricas parciais e distingue evidências históricas.
O aluno ainda precisa conferir o formato aceito pelo professor, preparar o
vídeo e atender os requisitos formais de `docs/enunciado.txt`, agora disponível.
