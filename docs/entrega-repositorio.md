# Revisão da entrega para o GitHub

Revisão realizada em 12/11/2026 para disponibilizar o projeto ao professor.

## Material incluído

- Código em `src/`, entrada `app.py`, scripts e testes.
- Dependências e configurações compartilháveis do VS Code.
- Datasets de avaliação em `evaluation/` e documentação das rubricas.
- Relatório técnico em Markdown e PDF, com suas cinco figuras.
- Vídeo do trabalho em ZIP, versionado via Git LFS (aproximadamente 370 MB).
- Evidências acadêmicas em JSON, CSV e Markdown em `artifacts/`.
- Baseline histórico de código, restrito ao arquivo existente usado nas comparações.

O baseline é material histórico, não uma segunda implementação ativa. Seus
notebooks não são necessários para iniciar a aplicação atual. Evidências
históricas mantêm suas datas e hashes originais; não comprovam uma execução
nova nem dispensam configurações e permissões para reproduzir integrações reais.
O relatório de testes offline é atualizado pela execução de `scripts/testar.py`.

## Material excluído pelo `.gitignore`

- `.env` e variantes com segredos; somente `.env.example` é publicado.
- `.venv/`, bytecode, caches e arquivos de empacotamento.
- `data/`: bancos SQLite, sessões, anotações, logs reais, índices FAISS,
  cache de tokenizador, auditoria e avaliações de conversas reais.
- Resultados temporários em `artifacts/`, incluindo diretórios de testes.
- Backups, logs, arquivos temporários e chaves privadas.

Os arquivos excluídos permanecem no computador do autor. O modo demo cria o
estado local necessário e não depende dos bancos ou índices operacionais.
O modo real exige configuração própria, credenciais e acesso ao cluster.
O vídeo pode ser baixado pelo link no README. Em clones locais, execute
`git lfs pull` com Git LFS instalado. O ZIP contém um MP4 e sua integridade
foi verificada; seu conteúdo audiovisual não foi revisado integralmente.

## Verificações

Foram examinados os arquivos destinados à publicação, o conteúdo do ZIP do
baseline, o texto extraído do PDF e as figuras do relatório. A busca por
padrões comuns de credenciais e por cópias das chaves locais não identificou
segredos nesses materiais. E-mails fictícios em testes verificam sanitização.
Essa verificação automatizada não constitui garantia absoluta de ausência de
informações sensíveis. Serviços, métricas e identificadores históricos necessários
ao estudo permanecem nas evidências acadêmicas.

Para analisar sem serviços externos, siga o README e inicie no modo demo.
As limitações acadêmicas continuam documentadas em `auditoria-rubricas.md`.
