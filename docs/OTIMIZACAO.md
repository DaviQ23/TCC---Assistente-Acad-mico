# Otimização para computadores com recursos limitados

Revisão de 18/10/2026, identificada nas novas execuções como `runtime_revision=limited-hardware-v1`. A base de comparação do código é o commit `2853d5f`.

## Decisões implementadas

| Parte revisada | Custo observado no código anterior | Mudança |
| --- | --- | --- |
| Upload de PDFs | Mantinha os bytes completos do upload em RAM durante a extração. | Grava e calcula SHA-256 em blocos de 64 KiB, sem manter essa cópia inteira. O próprio pypdf ainda pode carregar o PDF e suas estruturas. |
| Embeddings | Recarregava PyTorch/encoder a cada pergunta e reprocessamento. | Cache de vetores em SQLite local, limitado a 4096 entradas, reutilizando apenas textos idênticos com o mesmo snapshot e revisão do encoder. Textos novos ainda usam subprocesso CPU isolado. |
| Encoder ocioso | Manter o encoder aberto poderia economizar inicialização, mas conservaria centenas de MiB junto da LLM. | O processo continua encerrando após cada chamada. Cache preenchido evita iniciar o processo, sem manter PyTorch residente. |
| Corpus | Repetia leitura JSON/FAISS e parsing de metadados em consultas de status e recuperação. | Um índice/metadata reutilizável por assinatura de arquivo, com limite de 4 MiB de arquivos para retenção. Corpus maior é lido sob demanda; só seu resumo fica retido. O uso de RAM real inclui objetos Python e pode superar o tamanho dos arquivos. |
| Reprocessamento | Repetia toda a indexação quando nada mudava. | Índice com fingerprint atual é reaproveitado. `POST /api/documents/process?force=true` força reconstrução. Quando há mudança, embeddings de chunks idênticos podem ser reutilizados. |
| Invalidação | Fingerprint não identificava o snapshot local dos pesos. | Snapshot passa a participar do fingerprint e da chave de cache; mudança exige reconstruir o índice. |
| Ollama | Criava conexões HTTP novas e tinha residência fixa de cinco minutos. | Cliente local reutilizável com duas conexões; residência, threads e lote do prompt configuráveis. |
| Resposta na interface | O aluno esperava a resposta inteira para começar a ler. | Texto incremental via NDJSON, fila limitada a oito mensagens e atualização visual limitada por frame. Cada resposta continua sendo gerada pela LLM. |
| Medição | Percorria todos os processos com leitura de memória a cada 100 ms. | Descobre nomes/PIDs a cada segundo e amostra RSS apenas do backend, workers ativos e processos Ollama identificados a cada 100 ms. |
| SQLite | Executava criação de tabela em cada abertura e dependia do fechamento implícito. | Inicialização única por caminho, transações curtas, WAL para leitura/escrita concorrentes e fechamento explícito das conexões. A sincronização de escrita não foi reduzida para ganhar velocidade. |
| Histórico | Carregava respostas completas, fontes e registros de toda a instalação para mostrar dez itens. | Consulta paginada de dez resumos. Resposta/fontes são buscadas apenas ao abrir o item. Busca é feita no servidor, com intervalo de 250 ms entre digitações. |
| Resultados | Baixava prompts/fontes/respostas de toda a coleta e repetia leitura de todas as avaliações. | Consulta de projeções para tabela/gráficos; detalhe e avaliação recuperados por ID. Os resumos ainda crescem com o número de execuções. |
| CSV | Montava toda a exportação em RAM antes do download. | Produz cabeçalho e linhas em fluxo, lendo um registro completo de cada vez. |
| Tradução | Percorria toda a página a cada alteração do DOM, inclusive após traduzir seu próprio texto. | Observa e traduz apenas os trechos alterados; a observação é suspensa durante a própria tradução. |

Nenhuma dependência nova de produção foi adicionada. Modelo, matemática dos embeddings e regra de busca continuam os mesmos. Não há cache de respostas, descarte silencioso de trechos ou ajuste automático da qualidade para aparentar rapidez.

## Perfis disponíveis na administração

Em **Administração → Configurações técnicas** há dois botões que preenchem uma sugestão. Confira e salve para aplicar. Não são selecionados automaticamente por quantidade de RAM.

| Parâmetro | Priorizar pouca RAM | Priorizar respostas consecutivas |
| --- | --- | --- |
| Contexto | 4096 | 4096 |
| Chunk / sobreposição | 180 / 30 palavras | 180 / 30 palavras |
| Top-K | 2 | 2 |
| Máximo de geração | 256 tokens | 256 tokens |
| Lote do prompt | 32 | 128 |
| Threads | 2 | 0: decisão do Ollama |
| Manter LLM carregada | 0: liberar ao terminar | 300 segundos |
| Cache de embeddings | Ativado | Ativado |

Os valores existentes do protocolo não são substituídos automaticamente. Aumentar threads nem sempre reduz tempo; é necessário medir no computador alvo. Diminuir lote/contexto pode reduzir pressão de memória e também reduzir velocidade/completude. Liberar a LLM ao terminar economiza RAM ociosa, mas a próxima pergunta pode precisar recarregar o modelo. Retê-la favorece perguntas consecutivas.

O modelo `llama3.2:3b` não cabe confortavelmente em qualquer máquina antiga. Se não houver RAM suficiente, instale previamente um modelo local menor, como uma variante de 1B, e faça uma nova série experimental com seu próprio digest e avaliação de qualidade. Não há garantia de viabilidade em 2 ou 4 GB, nem detecção automática que troque o modelo.

Ao executar o Ollama em terminal, é possível restringir a uma inferência e um modelo, sem alterar configurações globais:

```sh
# macOS/Linux; encerre uma instância anterior antes de iniciar outra.
OLLAMA_NO_CLOUD=1 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 ollama serve
```

No PowerShell:

```powershell
$env:OLLAMA_NO_CLOUD="1"
$env:OLLAMA_NUM_PARALLEL="1"
$env:OLLAMA_MAX_LOADED_MODELS="1"
ollama serve
```

## Cache e validade do experimento

O cache fica em `backend/data/embedding-cache.sqlite3`, excluído do Git. Não armazena texto da pergunta, PDF ou resposta: guarda uma chave hash e o vetor. Embeddings também são dados locais que precisam de proteção e backup adequado.

A chave inclui texto exato, modelo, commit do snapshot local e revisão do encoder. Se o snapshot não puder ser identificado, a reutilização é desativada para aquela chamada. Vetores inválidos são rejeitados. Falhas de escrita/leitura do cache não devem impedir a geração: o cálculo é refeito e `embedding_cache_error` informa a limitação.

A capacidade de 4096 vetores MiniLM corresponde a cerca de 6 MiB de valores float32, além de páginas e índices SQLite. Há substituição das entradas menos recentes; o arquivo pode conservar páginas liberadas. Não se trata de limite físico exato do arquivo ou da RAM.

Novas execuções registram:

- `runtime_revision`, parâmetros do Ollama e `embedding_cache_enabled`;
- `embedding_cache_hits` e `embedding_cache_misses` (misses são textos únicos calculados);
- identificação do snapshot disponível e falhas do cache;
- `process_discovery_ms`, além das métricas já existentes.

Para medir recuperação sem reaproveitamento de vetores, **desative o cache** antes de começar a série. Para comparar uso cotidiano com cache, ative-o e separe as chamadas com hit das chamadas com miss. A leitura do índice e o próprio Ollama também têm caches; reinicie o backend/Ollama quando o protocolo exigir partida fria. Desativar esse cache não limpa caches do sistema operacional ou do Ollama.

Não misture médias das execuções anteriores e novas como se fossem a mesma configuração. Separe pela revisão de runtime, corpus/fingerprint, modelo e parâmetros no CSV. O primeiro uso dessa revisão requer reprocessar a base uma vez porque o fingerprint passa a incluir o snapshot do encoder.

## Medições locais realizadas

Os [dados técnicos completos](benchmarks/2026-10-18.json) são medições reais de software. Não são uma coleta de qualidade do TCC.

Ambiente: Apple M1 Pro, 16 GiB de RAM, Python 3.11.16, Ollama 0.35.0, inferência Metal e `llama3.2:3b`. As versões foram executadas sequencialmente, sem randomização ou teste de significância. Não foi simulada uma máquina antiga nem feita desconexão física da internet.

### Embedding da mesma pergunta

| Chamada | Antes | Otimizado |
| --- | --- | --- |
| Primeira | 6,533 s | 5,665 s — cálculo real |
| Segunda | 4,158 s | 0,0022 s — vetor reutilizado |
| Terceira | 4,822 s | 0,0014 s — vetor reutilizado |

O pico RSS observado de backend + encoder na segunda chamada foi aproximadamente 500 MiB antes e 32 MiB com o cache preenchido. Isso **não inclui memória da LLM, VRAM ou memória física exclusiva**. A primeira consulta otimizada continuou perto de 497 MiB nesse microbenchmark: não há redução geral do custo do encoder quando é necessário calculá-lo.

### Geração real local, limitada a 64 tokens

Foram feitas duas chamadas por modo e versão, com os dois PDFs locais e cinco chunks em uma cópia isolada da base. Os prompts textuais e as fontes recuperadas foram iguais; as respostas dessas quatro comparações também coincidiram. O lote do prompt otimizado foi 128 e a versão anterior usou o padrão implícito do Ollama.

| Observação | Antes | Otimizado |
| --- | --- | --- |
| SEM RAG, segunda chamada | 1,586 s | 1,399 s |
| COM RAG, primeira chamada | 10,083 s | 9,835 s |
| COM RAG, segunda chamada | 5,509 s | 1,531 s |

Cada linha corresponde a **uma execução observada** por versão, não a uma média representativa. Na segunda chamada COM RAG, a recuperação passou de 4,230 s para 0,0017 s por reutilizar o vetor. A geração isolada dessa resposta passou de 1,201 s para 1,481 s: portanto, não há evidência de que a geração de tokens tenha acelerado. O ganho total veio da recuperação.

Na chamada aquecida SEM RAG, o callback recebeu o primeiro fragmento em cerca de 0,046 s e a execução terminou em 1,399 s. Esse callback é observado no backend; não mede o primeiro texto pintado pelo navegador. A interface em fluxo permite exibir esse texto antes da conclusão, sem alegar que a inferência ficou instantânea.

### Histórico com carga sintética de software

Com 1000 registros sintéticos, o payload inicial passou de 11.353.780 bytes (todas as respostas) para 4.042 bytes (dez resumos). A busca continua incluindo o conteúdo das respostas no servidor; o detalhe é carregado separadamente. Os números não descrevem alunos nem respostas de uma coleta científica.

Os tempos e RSS dessa carga também estão no JSON. Carga sintética, caches do SO e ordem de execução impedem transformar essa observação em garantia para qualquer hardware.

## Reproduzir e continuar a avaliação

O script usa um diretório temporário, sem alterar a coleta. Modelos devem estar preparados. Execute na pasta do projeto:

```sh
.venv/bin/python scripts/benchmark_local.py --component embeddings --output results/benchmark-embeddings.json
.venv/bin/python scripts/benchmark_local.py --component history --records 1000 --output results/benchmark-history.json
.venv/bin/python scripts/benchmark_local.py --component inference --corpus backend/data --output results/benchmark-inference.json
```

No Windows, substitua `.venv/bin/python` por `.\.venv\Scripts\python.exe`. O teste de inferência precisa do Ollama e de PDFs/índice preparados; ele copia apenas documentos, índice e configurações para uma pasta temporária. Os relatórios não exportam a senha, os prompts, fontes ou respostas. A consulta de exemplo é sobre membrana plasmática; para avaliar RAG com pertinência, use corpus compatível ou adapte o script e registre a adaptação.

Para comparar código anterior, extraia o commit `2853d5f` em outra pasta e passe `--implementation CAMINHO`. Execute as versões uma por vez, com protocolo de aquecimento/ordem definido. Preserve os JSONs e repita em cada computador alvo.

Próximas medições necessárias: máquinas antigas reais, perguntas inéditas versus repetidas, tempos frios versus aquecidos, pico de memória com o sistema inteiro e avaliação humana das respostas sob contextos/modelos menores.

Foram considerados encoder residente e troca por runtime quantizado/ONNX. Não foram adotados nesta revisão: o primeiro retém RAM; o segundo acrescenta dependências, artefatos de modelo e outra condição metodológica que precisa ser validada. A embalagem como aplicativo continua sendo uma etapa posterior.

## Fontes técnicas

- [Ollama: parâmetros e keep_alive na API de chat](https://docs.ollama.com/api/chat).
- [Ollama: contexto, concorrência e uso de memória](https://docs.ollama.com/faq).

Os limites e os ganhos do projeto foram verificados no código e nas medições locais, não inferidos dessas referências.
