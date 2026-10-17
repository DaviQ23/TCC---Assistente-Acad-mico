# Executar o Assistente Acadêmico Local no macOS

Este guia parte do código do repositório. A arquitetura, o fluxo dos experimentos e os limites estão no [README principal](README.md).

## Preparar o computador

Instale Git, VS Code, Python 3.11 e [Ollama para macOS](https://ollama.com/download/mac). Em Apple Silicon, use Python ARM64 nativo. Caso já use Homebrew, uma opção é `brew install python@3.11`. Confira `python3.11 --version` antes de criar o ambiente.

Na preparação inicial com internet:

```sh
git clone https://github.com/DaviQ23/TCC---Assistente-Acad-mico.git
cd TCC---Assistente-Acad-mico
python3.11 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

Abra o aplicativo Ollama. Em outro terminal:

```sh
ollama pull llama3.2:3b
ollama list
ollama show llama3.2:3b
```

Se ele ainda não estiver em execução, use `ollama serve` e mantenha o terminal aberto. Não inicie um segundo servidor na porta 11434.

Volte ao terminal da pasta do projeto:

```sh
.venv/bin/python prepare_models.py
.venv/bin/python configurar_admin.py
```

A primeira linha baixa os embeddings. A segunda define a senha do grupo (mínimo de 12 caracteres, sem exibir a digitação). Faça isso com o mesmo usuário que executará a aplicação.

## Iniciar nas próximas utilizações

1. Abra o Ollama ou inicie `ollama serve` em um terminal.
2. Abra outro terminal na pasta do projeto.
3. Execute:

```sh
sh run.sh
```

O comando equivalente é:

```sh
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

4. Abra [http://localhost:8000](http://localhost:8000).
5. Mantenha o terminal aberto. Para parar o site, pressione `Control+C` nesse terminal.

O frontend inicia junto do backend. Não abra `index.html` pelo Finder. A preparação não precisa ser repetida a cada uso; depois dos downloads, a execução experimental pode acontecer offline.

## Primeiro experimento

- Em Início, confira Ollama, modelo e índice.
- Envie os PDFs em Base Documental e clique em Processar base e criar índice.
- Digite uma pergunta em Experimento e execute nos dois modos.
- Confira respostas, fontes e histórico.
- Entre em Administração para configurar o protocolo, organizar o banco de perguntas, avaliar e exportar os resultados.
- Saia da administração antes de entregar o navegador aos alunos.

## Erros frequentes

**`zsh: no such file or directory: .venv/bin/python`**

Use `pwd` para conferir a pasta. Ela deve conter `requirements.txt` e `.venv`. Entre na pasta correta; se ainda não houver ambiente, crie-o com `python3.11 -m venv .venv` e instale as dependências. Ao usar caminhos com espaços, coloque-os entre aspas.

**`address already in use` na porta 8000**

Confira se o site já abre. Para identificar o processo:

```sh
lsof -nP -iTCP:8000 -sTCP:LISTEN
```

Encerre o servidor anterior no terminal dele com `Control+C`. Não encerre processos desconhecidos.

**Ollama desconectado**

Abra o aplicativo Ollama ou execute `ollama serve`. Confira `ollama list`. O backend e o Ollama precisam estar ativos ao mesmo tempo.

**Processamento de embeddings falhou**

Prepare o modelo com internet antes do experimento. Confira se a `.venv` foi criada no próprio Mac com a arquitetura correta. A aplicação usa CPU, lotes pequenos e um subprocesso separado para os embeddings; consulte o erro no terminal para identificar a biblioteca envolvida.

**Interface antiga**

Use `Command+Shift+R`. Preferências de idioma, tema e texto ficam nesse navegador; o tema padrão é Branco.

## Preservar a coleta

Congele versões e registre modelo/hardware antes da coleta. Para backup, encerre o backend e copie `backend/data/`. Não publique essa pasta, os PDFs ou os CSVs no GitHub. Use a ficha [PROTOCOLO_OFFLINE.md](PROTOCOLO_OFFLINE.md) para validar a operação sem internet.
