# Acesso dos administradores

## Primeiro acesso — no computador do projeto

No terminal, dentro da pasta `assistente-academico`, execute:

```sh
.venv/bin/python configurar_admin.py
```

No Windows:

```powershell
.\.venv\Scripts\python.exe configurar_admin.py
```

Defina uma senha com pelo menos 12 caracteres e repita. A digitação não aparece na tela. Não existe senha padrão nem cadastro público de administrador.

Abra **Administração** no menu do site e entre com a senha definida. Os submenus **Resultados**, **Configurações técnicas** e **Banco de Perguntas** ficarão disponíveis. O grupo compartilha uma credencial nesta versão; não há contas individuais nem auditoria por integrante.

## Permissões

- Sem login: perguntas, respostas e fontes no experimento e histórico, sem métricas de pesquisa.
- Com login: resultados completos, gráficos, métricas, avaliações humanas, CSV e exclusão de execuções.
- A restrição é aplicada no backend, inclusive quando alguém tenta acessar diretamente a API. O histórico público utiliza uma lista explícita de campos permitidos.
- Os resultados continuam sendo registrados integralmente, mesmo nas execuções feitas por alunos.
- Configurações técnicas e todas as operações do Banco de Perguntas exigem login administrativo. A gestão de documentos mantém as permissões anteriores.

## Sessões e senha

Use **Sair da administração** antes de entregar o navegador a um aluno. A sessão expira em quatro horas e também ao reiniciar o backend. O cookie é HttpOnly e SameSite Strict. Em HTTPS, usa também Secure; a instalação atual continua em HTTP de loopback.

Para trocar ou recuperar a senha, execute novamente `configurar_admin.py` no computador do projeto. A alteração invalida as sessões anteriores. A senha é armazenada como hash PBKDF2-HMAC-SHA256 com salt aleatório e 600.000 iterações, na base SQLite local. Cinco tentativas em dez minutos bloqueiam temporariamente novos logins daquele IP. Esse limite está em memória e é reiniciado com o servidor.

A autenticação protege o acesso pelo site/API, não arquivos lidos diretamente por quem tem acesso ao computador e ao SQLite. Não disponibilize a pasta de dados aos alunos. Uma futura publicação na rede/internet requer configuração de HTTPS, origens e revisão das demais permissões; não altere apenas o endereço de escuta.


## Configurações e preferências
Configurações técnicas ficam em Administração → Configurações técnicas. GET e PUT /api/config exigem sessão administrativa. A página pública Configurações salva idioma da interface, tema e tamanho de texto no localStorage do navegador; não altera o protocolo científico. A gestão de documentos mantém as permissões anteriores.


## Banco de Perguntas
Disponível em Administração → Banco de Perguntas. Listar, cadastrar, editar e excluir perguntas pela API exige sessão administrativa. A seleção do banco no Experimento aparece apenas aos administradores; alunos digitam suas perguntas diretamente. Os cadastros existentes foram preservados.


## Controles de recursos
Configurações técnicas inclui perfis sugeridos para pouca RAM ou respostas consecutivas, cache de embeddings, tempo de residência da LLM, threads e lote. Os botões apenas preenchem o formulário: revise e salve. Mudar chunking exige reprocessamento. Cache e revisão de runtime ficam registrados nas novas execuções; consulte [docs/OTIMIZACAO.md](docs/OTIMIZACAO.md).


## Consumo atual nas configurações técnicas

O painel **Consumo atual do assistente** mostra RAM (RSS somado), CPU dos processos, CPU do computador e RAM disponível. A tabela separa API, encoder, Ollama e iniciador. Atualiza a cada dois segundos, pausando ao sair da seção ou ocultar a aba. A primeira leitura de CPU aguarda a segunda amostra. Leituras parciais são identificadas.

A CPU corresponde à capacidade total dos processadores lógicos (0–100%). A soma de RSS pode contar memória compartilhada mais de uma vez; não é memória física exclusiva. O navegador e a memória de GPU não entram nessa soma. Ollama inclui todas as instâncias locais detectadas. O painel é exclusivo da administração e não grava leituras na coleta; os resultados mantêm as métricas de cada execução.
