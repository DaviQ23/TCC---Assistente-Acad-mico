# Assistente Acadêmico Local

Sistema web experimental do TCC2 de Ciência da Computação:

> **Investigação da viabilidade de um assistente acadêmico baseado em LLM local e RAG em computadores com recursos limitados.**

A aplicação permite fazer perguntas científicas, consultar trechos de PDFs e comparar respostas de uma LLM local **com RAG** e **sem RAG**. O foco é registrar execuções reais e permitir análise humana de qualidade e desempenho.

Após a preparação inicial, o site, a geração de respostas, os embeddings, o índice e o armazenamento funcionam no próprio computador. Não há integração com APIs externas de geração ou embeddings.

Veja também a [revisão de otimização, medições e perfis de recursos](docs/OTIMIZACAO.md). As medições dessa revisão não garantem o mesmo desempenho em máquinas antigas.

## Como funciona

```text
Navegador: http://localhost:8000
           │ HTML, CSS e JavaScript locais / API REST
           ▼
         FastAPI
           ├── SEM RAG: pergunta
           └── COM RAG: pergunta → embedding CPU → FAISS → trechos
                                  │
                                  ▼
                    Ollama: http://127.0.0.1:11434
                         Modelo llama3.2:3b
                                  │
                                  ▼
                   Resposta + fontes + métricas reais
                                  │
                                  ▼
                         SQLite local / CSV
```

A resposta começa a aparecer enquanto o Ollama gera o texto; só execuções concluídas são registradas.

O FastAPI serve o frontend e a API. **Não é necessário Node.js, Firebase ou um servidor separado para o frontend.** O Ollama é um segundo processo local e precisa estar em execução.

## Funcionalidades

- Upload e processamento de até cinco PDFs com texto selecionável.
- Indexação conjunta dos documentos e recuperação dos trechos mais similares.
- Execução da mesma pergunta com e sem RAG, incluindo execução sequencial das condições.
- Histórico compartilhado desta instalação, com busca e resposta aberta abaixo da pergunta selecionada.
- Resultados administrativos com métricas, filtros, gráficos, avaliações humanas e exportação CSV.
- Banco de perguntas administrativo com categorias, respostas esperadas e referências.
- Preferências do navegador: português/inglês na interface principal, tema branco/escuro e texto padrão/ampliado. Aplicadas automaticamente.

A tradução da interface não traduz documentos nem respostas: o prompt de geração atual solicita respostas em português. Alguns textos técnicos administrativos permanecem em português.

## Acesso dos alunos e do grupo

| Área ou operação | Sem login | Administrador |
| --- | --- | --- |
| Início e preferências da interface | Sim | Sim |
| Fazer perguntas e consultar histórico, respostas e fontes | Sim | Sim |
| Base Documental: enviar, processar e remover PDFs | Sim | Sim |
| Resultados completos, métricas, exportação e exclusão de execuções | Não | Sim |
| Avaliação humana | Não | Sim |
| Configurações técnicas e informações de hardware | Não | Sim |
| Banco de Perguntas: listar, cadastrar, editar e excluir | Não | Sim |

As restrições administrativas também são verificadas na API. A versão atual mantém a gestão de documentos acessível sem login. O histórico é compartilhado entre os usuários da instalação; não há contas individuais de alunos.

## Preparação inicial

Use **Python 3.11 de 64 bits**, Git, VS Code e Ollama. Em Macs Apple Silicon, use Python nativo ARM64 e evite misturar instalações Intel/Rosetta no mesmo ambiente virtual.

A instalação das dependências e o download dos modelos exigem internet. Prepare tudo usando o mesmo usuário do sistema que executará o experimento. Não copie uma `.venv` entre computadores ou sistemas operacionais.

- [Python](https://www.python.org/downloads/)
- [VS Code](https://code.visualstudio.com/)
- [Git](https://git-scm.com/downloads)
- [Ollama](https://ollama.com/download)

### 1. Baixar o projeto

```sh
git clone https://github.com/DaviQ23/TCC---Assistente-Acad-mico.git
cd TCC---Assistente-Acad-mico
```

Abra essa pasta no VS Code. Todos os comandos seguintes devem ser executados na pasta que contém `requirements.txt`.

### 2. Criar o ambiente e instalar as dependências

**macOS/Linux** — use um Python 3.11 já instalado:

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

**Windows — PowerShell:**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Usamos o Python do ambiente diretamente; não é necessário ativá-lo ou alterar a política de execução do PowerShell. Sentence Transformers/PyTorch e o modelo local ocupam espaço e memória: a viabilidade precisa ser medida no computador alvo.

### 3. Preparar o Ollama e a LLM

Instale e abra o aplicativo Ollama. Em outro terminal:

```sh
ollama pull llama3.2:3b
ollama list
ollama show llama3.2:3b
```

Se o servidor Ollama ainda não estiver executando, inicie:

```sh
ollama serve
```

Mantenha esse terminal aberto. Se a porta `11434` já estiver ocupada pelo Ollama, aproveite a instância existente. Use um modelo baixado localmente; a aplicação rejeita modelos identificados como remotos. Registre o digest e a quantização efetivamente instalada antes da coleta.

### 4. Preparar os embeddings

**macOS/Linux:**

```sh
.venv/bin/python prepare_models.py
```

**Windows:**

```powershell
.\.venv\Scripts\python.exe prepare_models.py
```

Esse script baixa `sentence-transformers/all-MiniLM-L6-v2` para o cache local do usuário. Não envia PDFs, perguntas ou resultados. Durante o experimento, o encoder usa arquivos locais e modo offline; se o modelo não estiver disponível, o processamento informa a falha em vez de baixá-lo.

### 5. Configurar a senha dos administradores

**macOS/Linux:**

```sh
.venv/bin/python configurar_admin.py
```

**Windows:**

```powershell
.\.venv\Scripts\python.exe configurar_admin.py
```

Escolha uma senha com pelo menos 12 caracteres e confirme. A digitação não aparece no terminal. Não existe senha padrão. A credencial é compartilhada pelo grupo nesta versão; consulte [ADMINISTRACAO.md](ADMINISTRACAO.md).

## Iniciar o site

Com o Ollama em execução, abra outro terminal na pasta do projeto.

**macOS/Linux:**

```sh
sh run.sh
```

Ou execute diretamente:

```sh
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

**Windows:** execute `run.bat` ou:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Abra **[http://localhost:8000](http://localhost:8000)** e mantenha os processos abertos. Para encerrar, use `Ctrl+C` no terminal do backend. Não abra `frontend/index.html` diretamente.

A aplicação escuta apenas no próprio computador. Acesso de outro dispositivo, hospedagem pública e HTTPS exigem uma configuração específica; essa instalação não fornece um site público.

## Usar o assistente

1. **Início:** confira se Ollama e modelo estão disponíveis.
2. **Base Documental:** envie de 1 a 5 PDFs; limite de 20 MB e 500 páginas por arquivo.
3. Clique em **Processar base e criar índice**. Todos os PDFs adicionados participam da indexação. Chunks dos documentos competem pela similaridade: Top-K não garante uma fonte de cada PDF.
4. **Experimento:** digite uma pergunta. Escolha **SEM RAG** ou **COM RAG**, ou use **Executar os dois modos**. O modo selecionado é executado primeiro.
5. Consulte as respostas e, no modo COM RAG, as fontes recuperadas. A seleção do banco foi removida dessa tela; a administração pode usar o botão **Usar** dentro do Banco de Perguntas.
6. No histórico, clique em **Ver resposta completa**. A resposta aparece no próprio cartão da pergunta.
7. **Configurações:** ajuste idioma, tema ou texto; as escolhas são salvas nesse navegador.

O histórico exibe registros da instalação inteira. Não insira dados pessoais desnecessários nas perguntas, principalmente ao compartilhar o protótipo em sala.

## Administração e coleta do TCC

1. Abra **Administração** e entre com a senha definida no computador.
2. Os submenus **Resultados**, **Configurações técnicas** e **Banco de Perguntas** ficam disponíveis. Clique em Administração para recolher ou expandir o submenu.
3. Em **Configurações técnicas**, defina modelo, chunking, Top-K, temperatura, limite de geração, seed e contexto. Há perfis sugeridos para pouca RAM e respostas consecutivas, além de cache de embeddings, residência da LLM, threads e lote. Confira os valores e salve antes de aplicar; mudanças de chunking exigem reprocessamento. Registre também a condição de conectividade e como ela foi verificada.
4. No **Banco de Perguntas**, adapte as 15 perguntas iniciais (5 factuais, 5 de síntese, 5 interpretativas) aos artigos. Preencha respostas esperadas e referências; essas informações não são enviadas à LLM.
5. Execute perguntas idênticas nas duas condições, mantendo os mesmos parâmetros e corpus. Use repetições e alterne a ordem conforme seu protocolo.
6. Em **Resultados**, use **Visualizar**: a resposta e as métricas abrem abaixo da linha escolhida. A avaliação humana também abre junto dessa resposta.
7. Atribua notas de 1 a 5 para correção factual, relevância, completude, fundamentação e clareza. Não há avaliação automática pela LLM. Há uma avaliação por execução; salvar novamente substitui a anterior.
8. Os filtros afetam a tabela e os gráficos. **Exportar todos os registros em CSV** exporta todas as execuções, inclusive fora dos filtros.
9. Use **Sair da administração** antes de disponibilizar o navegador aos alunos. Reiniciar o backend também encerra as sessões.

Não são fornecidos resultados científicos prontos. Os gráficos dependem dos registros reais. Falhas de execução não produzem um registro de execução concluída; em um par, uma condição já concluída permanece salva se a seguinte falhar.

## Funcionamento sem internet

Depois de instalar dependências e baixar os dois modelos, o processamento experimental não exige internet. Os arquivos de interface são locais e não usam CDNs.

Para validar no computador alvo:

1. Prepare os componentes e o corpus.
2. Desligue o Wi-Fi e desconecte o cabo de rede; preserve evidências dessa condição.
3. Reinicie Ollama e backend ainda offline e abra o site local.
4. Declare **Sem internet** em Administração → Configurações técnicas.
5. Execute a mesma pergunta com e sem RAG, confira as respostas e registre as métricas.
6. Fora da série principal, adicione outro PDF local e reprocesse a base para testar a geração de embeddings offline.
7. Avalie, exporte CSV e confira a persistência após reiniciar o backend.

O indicador de conectividade é uma condição declarada pelo pesquisador. `navigator.onLine` é um sinal de rede do navegador, não uma prova de acesso à internet. Não fazemos sondagens a sites públicos. Use a ficha [PROTOCOLO_OFFLINE.md](PROTOCOLO_OFFLINE.md).

## Organização e armazenamento

```text
backend/
  main.py                 API, autorização e frontend local
  auth.py                 senha e sessões administrativas
  config.py               parâmetros e caminhos
  storage.py              SQLite
  rag/                    PDF, chunking, encoder e FAISS
  llm/ollama.py           comunicação com a LLM local
  experiments/            execução e amostragem de memória
  data/                   criado/preenchido durante o uso; fora do Git
frontend/
  index.html              estrutura e menu
  css/                    estilos e temas
  js/app.js               telas geradas em HTML/JavaScript
  js/preferences.js       preferências e tradução da interface
configurar_admin.py       configuração local da senha do grupo
prepare_models.py         preparação inicial dos embeddings
run.sh / run.bat           iniciar backend e frontend
```

Dados operacionais ficam em `backend/data/`: SQLite, PDFs originais, índice FAISS, chunks e cache local de embeddings. O cache evita recalcular vetores idênticos; pode ser desativado na administração para medições sem reaproveitamento. Registre cache frio/preenchido e revisão do runtime ao analisar o CSV. O SQLite também contém a credencial administrativa em forma de hash. Essa pasta, modelos, ambientes virtuais, backups e exportações não são publicados no Git.

Para backup, encerre o backend e copie a pasta inteira `backend/data/` para um local seguro. Ela não tem criptografia própria. `ACADEMIC_DATA_DIR` permite escolher outro diretório de dados; proteja-o da mesma forma.

## Testes de software

**macOS/Linux:**

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests -q
.venv/bin/python tests/check_admin_access.py
```

**Windows:**

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe tests/check_admin_access.py
```

Os testes criam dados temporários e substituem geração/encoder quando necessário. Validam software e permissões, e não demonstram a qualidade, velocidade ou independência da internet da inferência real. Registre separadamente as versões do computador da coleta:

```sh
# macOS/Linux; no Windows, use .\.venv\Scripts\python.exe
.venv/bin/python -m pip freeze > requirements-lock.txt
ollama --version > ollama-version.txt
ollama show llama3.2:3b > modelo-utilizado.txt
```

Guarde esses arquivos com o protocolo. Não atualize dependências ou modelos entre condições de uma mesma série.

## Solução de problemas

| Situação | O que conferir |
| --- | --- |
| `.venv/bin/python` não encontrado | Abra o terminal na pasta do projeto e crie a `.venv` com Python 3.11. No Windows, use `.venv\Scripts\python.exe`. |
| Porta 8000 já em uso | Tente abrir o site: pode já existir uma instância. Encerre a anterior no respectivo terminal antes de iniciar outra. |
| Ollama desconectado | Abra o aplicativo ou inicie `ollama serve`; mantenha-o executando. |
| Modelo indisponível | Confira `ollama list`. Baixe o modelo durante a preparação com internet. |
| Encoder não encontrado offline | Execute `prepare_models.py` com internet, no mesmo usuário e ambiente virtual da aplicação. |
| Índice ausente/desatualizado | Processe a base depois de adicionar/remover documentos ou alterar chunking. |
| PDF sem texto | PDFs digitalizados precisam de OCR local prévio. OCR não está incluído. |
| `Failed to fetch` | Confira se o backend continua ativo e se o site foi aberto por `localhost:8000`. Veja o terminal para diagnosticar a falha. |
| Falha nativa nos embeddings | Confira dependências/arquitetura e o log. O encoder roda em subprocesso CPU com uma thread e lotes pequenos; sua falha não deve encerrar a API. |
| Memória insuficiente | Reduza contexto/limite de geração ou use um modelo local menor. Registre a alteração antes de reiniciar a série. |
| Alteração visual não aparece | Atualize com `⌘+Shift+R` no macOS ou `Ctrl+Shift+R` no Windows. |
| Acesso administrativo expirou | Entre novamente. A sessão expira em quatro horas e após reinício do backend. |

Mantenha uma única instância com `--workers 1`. Mudar a porta também exige revisar as origens permitidas em `backend/main.py`.

## Documentação complementar

- [Guia para macOS](README_MACOS.md)
- [Otimização, perfis e benchmarks locais](docs/OTIMIZACAO.md)
- [Arquitetura, métricas e limites metodológicos](docs/ARQUITETURA.md)
- [Rotas da API e permissões](docs/API.md)
- [Administração e senha](ADMINISTRACAO.md)
- [Protocolo de validação offline](PROTOCOLO_OFFLINE.md)

O desempenho e a qualidade devem ser avaliados no computador e no corpus efetivamente utilizados pelo grupo.

## Aplicativo Windows — instalação para o piloto

A preparação do instalador e do pacote offline está em [desktop/README.md](desktop/README.md). No Windows do grupo, extraia o projeto e execute `desktop/windows/PREPARAR_WINDOWS.cmd`. Essa etapa baixa as ferramentas de construção e gera o instalador com modelos. O computador dos alunos recebe apenas o pacote final.

O instalador Windows ainda precisa ser compilado e validado nesse sistema. Use a [ficha de validação](desktop/VALIDACAO_WINDOWS.md) antes de distribuir. A interface atual e a base de desenvolvimento são preservadas; o aplicativo usa uma base separada e um perfil inicial econômico.
