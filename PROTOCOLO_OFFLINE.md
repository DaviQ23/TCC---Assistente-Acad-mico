# Ficha de validação da independência da internet

**Não preenchida. Não representa um resultado experimental.**

## Identificação

- Pesquisador:
- Data e horário (com fuso):
- Identificação do computador / CPU / RAM / GPU:
- Sistema operacional:
- Python / versões de dependências / Ollama:
- Modelo, digest e quantização:
- Modelo de embeddings:
- Corpus e fingerprint:
- Chunk size / overlap / Top-K:
- Temperatura / seed / contexto / limite de geração:
- Procedimento de aquecimento e ordem das condições:

## Preparação

- [ ] Dependências instaladas e versões congeladas.
- [ ] Modelo Ollama disponível localmente.
- [ ] Encoder baixado e armazenado localmente.
- [ ] PDFs carregados e índice criado.
- [ ] Banco de perguntas, respostas esperadas e referências revisados.
- [ ] Backup realizado antes da coleta.

## Execução offline

- [ ] Wi-Fi desligado e cabo de rede desconectado.
- [ ] Evidência da desconexão preservada (arquivo/local):
- [ ] Backend e Ollama reiniciados com a rede desconectada.
- [ ] Site reaberto em http://localhost:8000.
- [ ] Condição Sem internet declarada em Administração → Configurações técnicas.
- [ ] Nota de conectividade descreve o procedimento de verificação.
- [ ] Perguntas SEM RAG executadas.
- [ ] Mesmas perguntas COM RAG executadas.
- [ ] Respostas, fontes e métricas verificadas.
- [ ] Avaliações humanas salvas.
- [ ] CSV exportado e aberto sem internet.
- [ ] Persistência conferida após reinício do backend.

## Teste complementar de indexação offline

Fora da série controlada principal, adicione um PDF local ainda não indexado e reprocesse a base com a rede desconectada. Registre a alteração do corpus para não misturar as séries.

- [ ] Upload concluído offline.
- [ ] Embeddings gerados offline.
- [ ] Novo índice criado offline.
- [ ] Recuperação e resposta COM RAG concluídas.

## Registros

| Pergunta / ID | Par / IDs das execuções | Ordem | Condição de rede | Concluído? | Falha observada |
|---|---|---|---|---|---|
| | | | | | |

## Conclusão do pesquisador

- Evidências observadas:
- Falhas e limitações:
- Local do CSV e backup:
- Interpretação restrita às condições testadas:

Não conclua independência da internet somente pela cor do indicador. Relacione as execuções e exportações bem-sucedidas às evidências de desconexão.
