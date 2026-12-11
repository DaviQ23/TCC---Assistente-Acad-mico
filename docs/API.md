# API local e permissões

Base: `http://localhost:8000/api`. O frontend e a API compartilham a mesma origem. O esquema local está em `/openapi.json`; a interface Swagger externa não é necessária.

## Autenticação

A senha é definida fora do navegador com `configurar_admin.py`. O login cria um cookie de sessão HttpOnly, SameSite Strict, válido por quatro horas. Sessões ficam na memória do backend e expiram ao reiniciá-lo. Em HTTPS, o cookie recebe Secure.

| Método e rota | Acesso | Finalidade |
| --- | --- | --- |
| `GET /auth/session` | Público | Retorna se há senha configurada e se a sessão atual é administrativa. |
| `POST /auth/login` | Público, com limite de tentativas | Recebe `{"password":"..."}` e cria sessão. |
| `POST /auth/logout` | Sessão atual | Revoga o cookie/sessão. |

Não há cadastro público, tokens administrativos no JavaScript ou senha padrão. A autorização é aplicada no servidor. Os exemplos a seguir não devem ser usados para publicar uma senha real em logs ou repositórios.

## Rotas

| Método e rota | Acesso | Descrição |
| --- | --- | --- |
| `GET /resources` | Administração | Consumo atual de RAM/CPU por componente e do computador; leituras compartilhadas no máximo uma vez por segundo, sem persistência. |
| `GET /status` | Público | Ollama, modelo, documentos, estado do índice e ocupação. |
| `GET /documents` | Público | Lista metadados dos documentos. |
| `POST /documents/upload` | Público | Upload multipart com campo `file`. |
| `POST /documents/process` | Público | Processa o corpus; reutiliza índice inalterado. `?force=true` força a reconstrução. |
| `DELETE /documents/{id}` | Público | Remove PDF e metadados; é necessário reprocessar o índice. |
| `POST /experiment` | Público | Executa e registra uma pergunta; resposta completa ao final, com campos conforme a sessão. |
| `POST /experiment/stream` | Público | Mesmo corpo; fluxo NDJSON de texto e registro final, conforme a sessão. |
| `GET /history/page?offset=0&limit=10&search=&mode=` | Público | Até 50 resumos por página, total e busca nas perguntas/respostas. |
| `GET /history/{id}` | Público | Resposta/fontes de uma execução; campos técnicos somente se a sessão for administrativa. |
| `GET /history` | Público | Registros com pergunta, resposta, modelo, modo, data e fontes; sem métricas privadas. |
| `GET /experiments/{id}` | Administrador | Detalhe completo de uma execução. |
| `GET /results/summary` | Administrador | Projeções sem respostas/prompts/fontes para tabela e gráficos. |
| `GET /experiments` | Administrador | Execuções completas, incluindo avaliações. |
| `GET /results` | Administrador | Mesmos registros completos para análise. |
| `DELETE /experiments/{id}` | Administrador | Exclui execução e avaliação associada. |
| `GET /results/export` | Administrador | CSV de todas as execuções. |
| `POST /evaluation` | Administrador | Salva/substitui a avaliação humana de uma execução. |
| `GET /config` | Administrador | Parâmetros, hardware e informações Ollama. |
| `PUT /config` | Administrador | Valida e atualiza parâmetros. |
| `GET /questions` | Administrador | Banco de perguntas, respostas esperadas e referências. |
| `POST /questions` | Administrador | Cadastra pergunta. |
| `PUT /questions/{id}` | Administrador | Edita pergunta. |
| `DELETE /questions/{id}` | Administrador | Exclui pergunta do banco. |

## Executar uma pergunta

```json
{
  "question": "Qual é a função da membrana plasmática?",
  "mode": "com_rag",
  "pair_id": "identificador-do-par",
  "question_id": null,
  "connectivity": "offline",
  "browser_online": false,
  "connectivity_note": "Wi-Fi e cabo desconectados; condição verificada pelo pesquisador."
}
```

`mode`: `com_rag` ou `sem_rag`. `connectivity`: `preparation`, `limited` ou `offline`. Perguntas têm de 5 a 6000 caracteres. Para comparar as duas condições, mantenha pergunta/parâmetros e reutilize o `pair_id`, alterando o modo.

`POST /experiment` mantém a resposta única ao final para compatibilidade. A interface usa `POST /experiment/stream`, que retorna linhas JSON:

```json
{"type":"token","text":"Trecho de resposta"}
{"type":"result","record":{"id":"...","answer":"..."}}
```

O exemplo omite os demais campos. A linha `result` aparece somente após conclusão e persistência. Em falha, uma linha `error` traz `detail`; o status HTTP já pode ter sido enviado como 200, então o cliente deve verificar o tipo dos eventos. Texto parcial não é resultado concluído. A fila tem capacidade limitada, e desconexão interrompe a geração na próxima observação do callback; uma recuperação de embeddings já iniciada pode terminar antes dessa observação.

A busca paginada mantém o frontend sem baixar toda a coleta. `/history` e `/experiments` preservam listas completas por compatibilidade, mas não são usados para a navegação nova. O CSV também é entregue progressivamente.

A execução salva os dados completos independentemente do papel do usuário. Visitantes recebem apenas os campos públicos na resposta da API. O endpoint `/history` permanece sanitizado inclusive se chamado por administrador; o frontend administrativo carrega resumos e solicita os detalhes por ID.

## Avaliar uma resposta

```json
{
  "experiment_id": "id-da-execucao",
  "evaluator": "Identificador do avaliador",
  "correctness": 3,
  "relevance": 3,
  "completeness": 3,
  "grounding": 3,
  "clarity": 3,
  "notes": "Observações do avaliador humano."
}
```

As notas acima apenas ilustram o formato de uma requisição; não são resultados experimentais. Cada critério aceita inteiros de 1 a 5. Uma avaliação por execução é armazenada; outra gravação substitui a anterior.

## Respostas de erro

- `400`: entrada operacional inválida, PDF inadequado, índice desatualizado ou contexto excessivo.
- `401`: sessão administrativa ausente/inválida.
- `403`: origem não permitida para operação de escrita.
- `404`: registro não encontrado, quando verificado pelo endpoint.
- `409`: operação exclusiva já em andamento.
- `422`: validação de campos e limites do esquema.
- `429`: limite de tentativas de login.
- `503`: indisponibilidade local, erro de embeddings ou administração ainda não configurada no login.

A aplicação permite hosts locais e origens de escrita `http://localhost:8000` e `http://127.0.0.1:8000`. Alterar endereço/porta requer revisar essas regras. Não desabilite as verificações apenas para publicar na internet.


Os parâmetros novos de `/config` são `embedding_cache` (booleano), `ollama_keep_alive_seconds` (0–1800), `num_thread` (0–64; 0 preserva a decisão do Ollama) e `num_batch` (16–512). Consulte [OTIMIZACAO.md](OTIMIZACAO.md) antes de misturar coletas de versões distintas.

## Consumo atual

`GET /api/resources` exige autenticação antes de coletar dados. Retorna `groups` (backend, encoder, ollama e launcher), RSS em MiB, CPU normalizada pela quantidade de processadores lógicos, dados globais em `system`, horário da leitura e indicadores de leitura parcial. `null` representa CPU sem duas amostras válidas ou leitura indisponível; zero é utilizado para grupo comprovadamente sem processos. PIDs reutilizados não herdam o histórico de CPU. Depois de mais de 10 segundos sem amostrar, a CPU aguarda uma nova linha de base.

A interface consulta a cada dois segundos, somente nas configurações técnicas visíveis. O monitor não cria thread de coleta permanente nem salva dados. Os nomes Ollama são identificados entre todas as instâncias locais; a soma RSS pode incluir páginas compartilhadas. Não inclui navegador nem medição de GPU. O iniciador só é incluído quando é o processo pai identificado como `desktop.launcher`. Essas leituras são distintas dos picos por experimento.
