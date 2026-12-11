# Arquitetura e metodologia

## Objetivo e componentes

O sistema é uma ferramenta de coleta para investigar a viabilidade de respostas científicas com uma LLM local e RAG em computadores com recursos limitados. A interface organiza as execuções; não define automaticamente qual resposta tem mais qualidade.

| Componente | Responsabilidade |
| --- | --- |
| Frontend HTML/CSS/JavaScript | Perguntas, fontes, histórico e preferências; resultados e protocolo conforme a sessão administrativa. |
| FastAPI | Serve frontend/API, valida entradas e permissões, coordena as operações. |
| pypdf | Extrai texto por página física do PDF, com numeração a partir de 1. |
| Chunker | Divide por palavras, sem atravessar páginas, preservando origem e identificador. |
| Encoder local | Cria vetores CPU em subprocesso isolado com o mesmo Python da API. |
| FAISS IndexFlatIP | Busca exata por produto interno de vetores normalizados, equivalente à similaridade de cosseno. |
| Ollama | Gera a resposta via `/api/chat` no loopback. |
| SQLite e arquivos locais | Guardam configurações, PDFs, chunks, índice, perguntas, execuções e avaliações. |

## Preparação e operação local

Instalação de bibliotecas e download dos modelos são etapas preparatórias. `prepare_models.py` baixa os pesos do encoder. Durante as chamadas experimentais, `local_files_only=True`, as variáveis de modo offline e a CPU impedem que o encoder dependa de download.

A URL Ollama é fixa em `http://127.0.0.1:11434`. As requisições ignoram proxies do ambiente e não seguem redirecionamentos. O frontend utiliza apenas recursos locais. A aplicação recusa modelos marcados como remotos/cloud.

A condição de conectividade é uma declaração do pesquisador, registrada com o sinal do navegador e observações; não há teste automático em sites externos. Para comprovar operação offline, siga [o protocolo](../PROTOCOLO_OFFLINE.md) e preserve evidências do sistema operacional.

## Indexação de múltiplos PDFs

1. O upload valida extensão/conteúdo, tamanho, duplicação por SHA-256 e texto extraível.
2. PDFs protegidos por senha, sem texto e com mais de 500 páginas são rejeitados. Não há OCR embutido.
3. Todos os documentos da base são lidos e seus chunks são reunidos no mesmo índice.
4. Por padrão são 350 palavras e 60 de sobreposição. Cada chunk guarda documento, página e ID.
5. O MiniLM tem limite de tokens menor que certos chunks de 350 palavras. O tokenizer gera janelas com tokens especiais, sem decodificação/re-tokenização intermediária.
6. Cada janela é codificada e normalizada; calcula-se a média dos vetores das janelas e aplica-se normalização L2 final.
7. O worker usa CPU, uma thread e lotes de até quatro janelas. O processo termina ao concluir cada chamada. Uma falha nativa do encoder é tratada pela API como erro de processamento; essa proteção não cobre toda possível falha nativa de outras bibliotecas.
8. FAISS persiste os vetores, e `index.json` persiste chunks, páginas e fingerprint. O fingerprint leva em conta documentos, modelo/revisão do encoder e chunking.

Mudanças em documentos, tamanho ou sobreposição tornam o índice desatualizado. Reprocesse antes de executar COM RAG. Em uma busca, os Top-K trechos podem vir de qualquer documento: não existe uma quota obrigatória por PDF.

## Condições experimentais

**SEM RAG:** instrução acadêmica comum e pergunta, sem contexto documental.

**COM RAG:** embedding da pergunta, busca Top-K (inicialmente 3), contexto dos trechos e instrução adicional para usar as evidências, citar `[F1]`, `[F2]` etc. e explicitar insuficiência.

A comparação envolve esses dois pipelines, incluindo a instrução contextual. Os PDFs não são enviados integralmente à LLM a cada pergunta. A fonte recuperada mostra o texto enviado como contexto; não comprova que toda afirmação da resposta foi fiel à fonte.

Não há histórico conversacional nos prompts. O histórico da interface serve para consultar execuções salvas. As respostas esperadas do banco são referências de avaliação humana e não entram no prompt de geração.

## Parâmetros iniciais

| Parâmetro | Valor |
| --- | --- |
| LLM | `llama3.2:3b` |
| Embedding | `sentence-transformers/all-MiniLM-L6-v2` |
| Chunk / sobreposição | 350 / 60 palavras |
| Top-K | 3 |
| Temperatura | 0,1 |
| Máximo de tokens gerados | 512 |
| Seed | 42 |
| Janela de contexto | 8192 |
| Ollama keep-alive | 5 minutos |

Os parâmetros são configuráveis na administração; o encoder desta versão é fixo. A quantização deve ser conferida na instalação real com `ollama show`, pois o nome da tag sozinho não a documenta.

A guarda de contexto usa uma estimativa conservadora em bytes UTF-8, com reserva para geração; não é o tokenizer exato da LLM. Se a pergunta/contexto exceder o orçamento, a requisição é rejeitada. Reduza Top-K/chunks/pergunta ou altere a janela antes de reiniciar a série controlada.

## Métricas registradas

| Campo | Definição |
| --- | --- |
| `date` | Data/hora UTC em ISO 8601. A interface apresenta no fuso do navegador. |
| `total_seconds` | Intervalo com `perf_counter` incluindo amostragem, recuperação e geração. Exclui consulta prévia de disponibilidade, gravação SQLite, rede do navegador e renderização. |
| `retrieval_seconds` | Embedding da pergunta, inicialização/carregamento do encoder em subprocesso, leitura do índice e busca. Zero SEM RAG. |
| `llm_request_seconds` | Tempo da requisição HTTP local até o fim do stream do Ollama. |
| `generation_seconds` | `eval_duration` informado pelo Ollama, convertido para segundos. |
| `ttft_seconds` | Da requisição ao primeiro fragmento textual não vazio recebido do Ollama. Exclui recuperação e não mede um primeiro token visível no navegador. |
| `tokens` / `tokens_per_second` | `eval_count` e sua divisão pela duração de avaliação do Ollama, quando disponíveis. |
| `backend_baseline_mb` | RSS do backend no início. |
| `backend_peak_mb` | Maior RSS amostrado do backend Python. |
| `backend_with_encoder_peak_mb` | Pico da soma simultânea de RSS do backend e dos workers ativos do encoder; pode contar páginas compartilhadas. Nulo quando a leitura do encoder é limitada. |
| `ollama_peak_mb` | Pico da soma de RSS dos processos acessíveis cujo nome contém Ollama; pode incluir outros trabalhos. |
| `memory_sample_ms` | Intervalo nominal de 100 ms; enumeração de processos e agendamento podem aumentar o intervalo real. |

Os campos de memória usam MiB, embora a interface abrevie MB. Não há medição de VRAM nem isolamento da memória física exclusivamente usada pelo experimento. Processos inacessíveis podem tornar a observação parcial ou indisponível; consulte os indicadores de limitação registrados. Não some RSS como se fosse memória física exclusiva.

Modelo/digest, parâmetros, hardware, corpus/fingerprint, quantidade de documentos/chunks, prompts, fontes, conectividade e `pair_id` são guardados junto das execuções. `top_k` é nulo SEM RAG. Campos não medidos permanecem nulos; não são estimativas inventadas. Similaridade não é probabilidade de correção.

## Controle e limitações

- Mantenha pergunta, modelo/digest, corpus, parâmetros e versões constantes entre condições.
- Defina aquecimento, ordem e número de repetições previamente. O Ollama pode carregar o modelo na primeira execução; cada chamada de embeddings carrega seu encoder em um novo subprocesso.
- Seed não garante resultados idênticos entre hardware ou versões. CPU/GPU, caches e outros processos afetam os tempos.
- Top-K por similaridade pode não recuperar a informação necessária. Avalie também a adequação do MiniLM ao português e o efeito da média de janelas.
- PDFs com múltiplas colunas podem ter ordem de leitura inadequada. Inspecione os trechos.
- Gráficos são descritivos: médias não demonstram significância e podem misturar configurações. Separe séries pelo CSV/fingerprint/pares.
- A avaliação humana tem cinco critérios de 1 a 5 e observações; não é produzida pelo modelo.
- Uma instância, um worker. A exclusão mútua é interna à instância; não execute dois servidores sobre a mesma pasta de dados.

Nenhuma conclusão sobre viabilidade, superioridade do RAG ou desempenho é presumida nesta documentação.


## Revisão de otimização

Na revisão `limited-hardware-v1`, há cache limitado de vetores, retenção limitada do índice, histórico paginado, projeções de resultados e CSV incremental. O encoder permanece em subprocesso, encerrado após o cálculo. O snapshot do modelo passa a integrar o fingerprint; reprocessar a base uma vez é necessário na migração.

O Ollama recebe `num_batch=128` por padrão e residência configurável (300 segundos inicialmente). `num_thread=0` não envia uma restrição de threads. Os valores já configurados de contexto/modelo/chunking não são substituídos automaticamente. O frontend recebe o texto progressivamente, mas `ttft_seconds` continua medindo a requisição Ollama, e não o primeiro texto pintado no navegador.

A amostragem RSS continua nominalmente em 100 ms; a descoberta dos processos Ollama passa a 1000 ms, com descobertas inicial/final. Processos muito breves e picos entre amostras podem ser perdidos. Compare revisões separadamente e leia os flags de limitação de leitura.

Consulte [OTIMIZACAO.md](OTIMIZACAO.md) para métricas, cache, perfis, tradeoffs e medições reais limitadas ao computador utilizado.
