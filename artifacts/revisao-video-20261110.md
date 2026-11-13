# Revisão da gravação de apresentação

Arquivo analisado: `C:/Users/pablo/Videos/2026-11-10 16-59-59.mp4`.
Data da revisão: 10/11/2026. Duração: 1h15min03,6s. Tamanho: 3.471.085.359 bytes.
Vídeo: 1280 × 720, 30 fps, HEVC. Áudio: AAC estéreo.

## Método e alcance

Revisão por quadros distribuídos ao longo da gravação, quadros adicionais nos
trechos relevantes e transcrição automática local da faixa de áudio. Não foi
uma reprodução audiovisual contínua de todos os quadros. A transcrição pode
errar nomes como FAISS, SQLite, NLI e LangSmith; os pontos abaixo combinam fala
e inspeção das telas. O vídeo e o áudio não foram enviados a um serviço externo.
Os tempos são aproximados, relativos ao início da gravação.

## Parecer

A gravação contém uma demonstração operacional aproveitável e evidência clara
de memória entre turnos. Recomenda-se preparar uma versão final mais objetiva,
com webcam e uma exposição mais direta da validação NLI e das avaliações.
Esta revisão não declara atendimento integral às rubricas nem aprovação acadêmica.

## Trechos observados

| Tempo aproximado | Evidência e avaliação |
|---|---|
| 00:00–03:00 | Apresentação do problema e das fontes. Na abertura, o aluno informa que gravou sem webcam. A imagem do apresentador também não aparece nos quadros examinados. |
| 05:15–05:45 | PowerShell mostra o manifesto FAISS: `text-embedding-3-small`, 1.536 dimensões e 187 vetores. Mostra também consultas SQLite para versão e nomes de tabelas. É uma boa introdução técnica; esses comandos mostram estrutura/metadados, não substituem a busca histórica exibida em seguida. |
| 07:37–12:40 | Pergunta sobre pods e histórico do auth, seguida de resultados operacionais e mensagens históricas. O registro original e o stack trace aparecem. Há distinção útil entre registro passado e estado atual. |
| 12:49–14:00 | Continuação “e as métricas dele?” mantém auth como alvo e mostra CPU/memória. É a evidência mais clara de memória entre turnos no executor principal. |
| 16:36–17:40 | Nova conversa seguida de pergunta com pronome recebe pedido de identificação do serviço. Demonstra isolamento do contexto. |
| 18:00–50:30 | Explicação extensa da estrutura e navegação pelo código. Há conteúdo técnico, mas a exposição pode ser comprimida para um fluxo visual e poucas funções centrais. |
| 51:00–59:00 | Notas, persistência e recuperação são exploradas, com tentativas e procura por controles. Em um dos exemplos, a anotação “Meu nome é pablo” aparece como referência para uma pergunta sobre CPU. Esse retorno não demonstra relevância da fonte para a pergunta; convém usar pares de nota/pergunta coerentes ou explicar explicitamente a limitação. |
| 59:00–01:03:00 | Apresentação da recuperação e explicação do ranking de mensagens e da ocorrência. JSON longo ocupa a tela; destacar consulta, resultado e referência tornaria a conclusão mais fácil de acompanhar. |
| 01:03:35–01:09:00 | LangSmith é aberto e as execuções, entradas, tempos e ferramentas são explorados. A parte contém navegação e hesitação; escolher previamente uma execução e seus feedbacks deixaria a demonstração mais clara. Tracing e relatório de avaliação devem ser identificados como evidências distintas. |
| 01:09:00–01:10:30 | A área de NLI e o mapa das rubricas aparecem, mas a revisão não identificou uma demonstração clara de premissa, afirmação, escores e decisão de bloqueio/aprovação. Complementar esse ponto. |
| 01:12:00–01:14:40 | Consulta geral retorna um panorama por serviço, incluindo sinais de erro em workers. É um exemplo adicional útil, separado da demonstração principal com agente e memória. |

## Ajustes antes da entrega

1. **Webcam:** o enunciado exige tela e imagem do aluno (`docs/enunciado.txt`,
   linhas 85–88). A justificativa na abertura registra a dificuldade, mas não
   equivale à dispensa do requisito. Se houver autorização do professor para
   entregar sem webcam, preserve essa autorização; esta revisão não a presume.
2. **Objetividade:** preparar uma defesa de aproximadamente 15–20 minutos como
   recomendação editorial, não como limite imposto pelo enunciado. A gravação
   longa pode ser material complementar se o formato de entrega permitir.
3. **NLI:** mostrar um caso real ou um experimento controlado identificado com
   a evidência, a afirmação, os três escores e o resultado da verificação.
   Explicar que a checagem atual usa campos controlados e que os limiares são
   experimentais. Detectar marcadores de erro nos logs é outro mecanismo.
4. **Avaliação:** no LangSmith, abrir uma execução já escolhida, mostrar pergunta,
   chamada da ferramenta, argumentos/retorno e feedbacks. Apresentar também o
   relatório de avaliação solicitado, distinguindo métricas de fluxo e qualidade
   semântica. Não tratar a página de tracing como comprovação de todas as rubricas.
5. **Legibilidade:** aumentar zoom do navegador e fonte do editor/terminal antes
   de gravar. O texto fica pequeno em várias telas do vídeo 720p.
6. **Exemplos preparados:** usar uma nota sobre CPU e uma pergunta sobre CPU,
   depois uma nota de identificação e uma pergunta de identificação. Evitar
   alternar os exemplos mantendo resultados anteriores na tela sem explicação.
7. **Precisão da defesa:** explicar o que foi implementado e os limites conhecidos.
   A matriz atual registra 23 critérios com evidência e 6 parciais; o vídeo não
   altera esse status por si só. A versão do PDF e as evidências entregues devem
   corresponder ao código apresentado.

## Sequência sugerida para uma nova defesa

| Duração sugerida | Conteúdo |
|---|---|
| 1 min | Identificação, problema e objetivo. Tela e webcam visíveis. |
| 2 min | Arquitetura: fontes, ferramentas, agente, memória e validação. |
| 5 min | Pergunta real sobre auth; chamada à API e retorno; continuação com “e as métricas dele?”; isolamento em nova conversa. |
| 2 min | SELECT de registros existentes e busca histórica FAISS, com filtros e referência de origem. |
| 2 min | NLI: premissa, afirmação, escores e decisão; limites do método. |
| 3 min | LangSmith: trajetória e avaliação, com modo/data/dataset identificados. |
| 2 min | Um experimento acadêmico representativo, limites e conclusão. |

O vídeo original não foi alterado, publicado nem enviado ao professor.
