# Validação de software e coleta científica

A documentação descreve o comportamento implementado. O projeto não inclui uma coleta científica preenchida nem resultados que demonstrem superioridade de qualquer condição.

## Verificações de software

Os comandos de validação são:

```sh
.venv/bin/python -m pytest tests -q
.venv/bin/python tests/check_admin_access.py
```

Os testes usam diretório temporário separado. A extração PDF, a busca FAISS e o armazenamento são exercitados com dados de teste; geração e encoder são substituídos quando necessário. Os testes de acesso verificam login, revogação, restrições administrativas e sanitização do histórico público. Esses testes não medem qualidade nem desempenho da IA.

Também é necessário conferir no navegador as preferências, navegação, abertura dos detalhes no histórico/resultados e fluxo de avaliação conforme o papel do usuário.

## Validações a executar no computador da coleta

- Baixar e verificar o modelo Ollama e o encoder com o usuário correto.
- Processar os PDFs reais e inspecionar os trechos/páginas recuperados.
- Executar perguntas idênticas nos dois modos e registrar pares, versões, hardware e corpus.
- Controlar aquecimento, ordem, repetições e concorrência.
- Avaliar as respostas por critérios humanos previamente definidos.
- Executar a ficha [PROTOCOLO_OFFLINE.md](PROTOCOLO_OFFLINE.md), preservando evidências da desconexão.
- Conferir CSV, campos nulos/limitações de amostragem e persistência após reiniciar.

Falhas, tempos e conclusões devem ser preenchidos pelo pesquisador a partir dessas execuções reais.


A revisão de otimização acrescenta testes de cache/invalidação, banco inacessível/corrompido, fechamento de conexões, paginação e projeções, descoberta de processos, entrega incremental, cancelamento e restrições de parâmetros. As medições técnicas locais e suas limitações estão em [docs/OTIMIZACAO.md](docs/OTIMIZACAO.md).
