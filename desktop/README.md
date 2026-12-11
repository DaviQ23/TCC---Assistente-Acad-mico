# Aplicativo — versão piloto para Windows

Esta entrega acrescenta instalação e inicialização ao protótipo. A interface experimental permanece a mesma. O computador dos alunos não precisa de VS Code, Node.js, Python global ou Ollama instalado separadamente.

**Estado da entrega:** supervisor e testes verificados no macOS com Python 3.11; receita de construção Windows implementada. O `.exe` precisa ser gerado e validado no Windows disponível ao grupo. Ainda não há instalador Windows compilado ou validação em uma máquina com 4 GB. A migração para Python 3.13 no pacote deve passar por esse teste; o ambiente de desenvolvimento existente não é alterado.

## 1. Preparar o instalador no Windows do grupo

Esta etapa é do grupo, antes da atividade. Requer internet e espaço para downloads, pacote descompactado e instalador simultaneamente. O espaço necessário para construir é maior que o da instalação final; use um computador com espaço livre suficiente. Não faça esta construção nos computadores dos alunos.

1. Copie ou extraia o projeto completo para uma pasta local do Windows. Se baixou um ZIP, extraia tudo antes de continuar.
2. Abra `desktop/windows/PREPARAR_WINDOWS.cmd` com dois cliques.
3. O assistente baixa um Python privado de construção, verifica SHA-256 e prepara o pip. Não altera o PATH nem instala Python globalmente.
4. Baixa o compilador Inno Setup e verifica sua assinatura digital. O Windows pode pedir autorização para componentes oficiais; não é preciso desativar o antivírus.
5. Resolve as dependências Windows e baixa PyTorch do índice CPU. O pacote não inclui CUDA do PyTorch.
6. Baixa o arquivo oficial do Ollama, valida o SHA-256 publicado na release e retira diretórios explicitamente destinados a GPU. Preserva as bibliotecas CPU e valida geração real no pacote offline.
7. Baixa o modelo `llama3.2:1b` e o encoder MiniLM. Essa escolha é experimental e precisa de avaliação; não há promessa de qualidade equivalente ao modelo 3b.
8. Testa importações, encoder e uma geração curta CPU. Esses testes são verificações técnicas em dados temporários, não resultados de qualidade do TCC.
9. Compila o instalador em `dist/windows/`.

**Copie o arquivo `AssistenteAcademico-Windows-offline.exe` e TODOS os arquivos `.bin` gerados para a mesma pasta do pendrive.** O instalador usa arquivos divididos para acomodar pacotes grandes. Não basta levar apenas o EXE.

Se a construção falhar, a janela informa o motivo e não declara o pacote concluído. Não distribua saídas parciais. Para reconstruir, preserve a saída antiga e use outro `--output`, ou remova apenas `dist/windows` depois de guardar o instalador anterior.

### Alternativa para quem já possui as ferramentas

Python de construção: 3.13 x64; runtime incluído: CPython 3.13.16 embeddable x64. Use a versão aprovada para a coleta e não altere dependências durante a série.

```powershell
py -3.13 desktop/windows/build.py --offline --iscc "C:\caminho\Inno Setup 6\ISCC.exe"
```

Para gerar a modalidade sem os pesos (as bibliotecas e o motor continuam incluídos):

```powershell
py -3.13 desktop/windows/build.py --iscc "C:\caminho\Inno Setup 6\ISCC.exe" --output dist/windows-online
```

Use `--ollama-version vX.Y.Z` para repetir uma versão já aprovada e `--model llama3.2:3b` para preparar outra condição. A versão resolvida do motor, checksums, digest do modelo offline e versões Python são registrados. A primeira resolução das bibliotecas usa os intervalos do projeto; para reproduzir exatamente uma entrega, arquive o instalador, manifesto e wheels daquela construção.

## 2. Instalar no computador da escola

1. Execute o instalador offline, com os arquivos `.bin` ao lado.
2. A instalação fica no perfil do usuário, sem exigir Python global. Se faltar o Microsoft Visual C++ Runtime, o instalador oficial incluído poderá solicitar autorização administrativa. Uma reinicialização pode ser necessária.
3. Abra o atalho **Assistente Acadêmico Local**.
4. O painel inicia o motor privado e verifica o encoder local uma vez nesta instalação. Aguarde essa primeira validação.
5. Crie a senha administrativa do grupo. A senha não é distribuída no pacote e não aparece nos comandos ou logs.
6. Clique em **Abrir assistente**.
7. Utilize os PDFs e os fluxos existentes normalmente.
8. Ao terminar, volte ao painel e clique em **Encerrar aplicativo e liberar recursos**. Fechar somente a aba não encerra os serviços.

A modalidade online usa **Preparar com internet** no painel. Somente essa ação baixa os modelos. O modo de uso experimental não baixa pesos nem envia documentos. Se um download falhar, tente a preparação novamente; o cache já obtido pode ser reaproveitado pelas ferramentas. O iniciador não promete retomada integral de todos os tipos de download.

Se o botão Abrir não aparecer, verifique a mensagem e a seção Diagnóstico. Se já existir outro servidor em 8000, encerre-o normalmente. O aplicativo não mata processos alheios para liberar portas.

## 3. Perfil econômico inicial

Aplicado somente à base nova criada pelo aplicativo:

| Parâmetro | Valor inicial |
|---|---|
| Modelo | llama3.2:1b |
| Execução | CPU, sem dependência de GPU |
| Janela | 4096 tokens |
| Geração máxima | 256 tokens |
| Chunk / sobreposição | 120 / 20 palavras |
| Top-K | 2 |
| Threads de geração | 2 |
| Lote de geração | 32 |
| Permanência do modelo após resposta | 0 segundos |
| Requisições simultâneas ao motor | 1 |
| Encoder | CPU, subprocesso descartável, 1 thread |

O contexto de 4096 permite acomodar os trechos sob a guarda conservadora de bytes do protótipo. Perguntas extensas ainda podem exigir reduzir fontes ou ajustar contexto. O encoder não permanece carregado depois de calcular os vetores. O supervisor usa biblioteca padrão e o painel utiliza o navegador existente.

Esses valores são um ponto de partida. Não comprovam viabilidade em 4 GB. O Windows e o navegador também consomem RAM; liberar o modelo após cada resposta aumenta o custo de carregamento da próxima. Se outra instalação do Ollama estiver aberta, o painel avisa; o pesquisador decide encerrá-la. Mesmo uma CPU de 64 bits pode não suportar as instruções exigidas pelas bibliotecas atuais.

Configurações e resultados existentes são preservados. O aplicativo cria uma base própria, sem copiar a coleta de desenvolvimento. Alterações de modelo e perfil devem separar as séries de análise; o registro inclui modelo, parâmetros, versão do aplicativo e uso obrigatório de CPU. Os campos novos também entram no CSV administrativo.

## 4. Arquivos locais e portas

- Programa: `%LOCALAPPDATA%\Programs\AssistenteAcademico`.
- Dados: `%LOCALAPPDATA%\AssistenteAcademico\study`.
- Logs: `%LOCALAPPDATA%\AssistenteAcademico\logs`.
- Modelos: `resources/` dentro da instalação do programa, sem duplicação em caches globais de modelos.
- Painel: `127.0.0.1:8765`; assistente: `127.0.0.1:8000`; motor privado: `127.0.0.1:11435`.

O Ollama externo em 11434 não é modificado. O backend de desenvolvimento continua usando 11434 normalmente; somente o iniciador seleciona o motor privado. O backend rejeita endereços de inferência fora de `127.0.0.1`.

A senha administrativa é derivada e salva na base local. O painel utiliza uma capacidade aleatória por sessão, verificação de origem e endereço de loopback; o token não é enviado a sites externos. O sistema é destinado ao usuário local da máquina, não a execução compartilhada na rede.

Ao atualizar, encerre o aplicativo pelo painel primeiro. Ao desinstalar, a pasta `study` e os logs permanecem fora da pasta do programa. Os modelos incluídos no instalador são removidos junto dos arquivos registrados; arquivos adicionados posteriormente pelo download podem permanecer. Faça backup da pasta `study` com o aplicativo encerrado. Para remover dados pessoais definitivamente, o responsável deve excluir a pasta de dados após o backup desejado.

## 5. Validação obrigatória antes da escola

Preencha `desktop/VALIDACAO_WINDOWS.md` no Windows real:

- Instalação em conta que não tenha ambiente Python ou Ollama preparado.
- Primeiro uso com internet desconectada, usando o pacote completo.
- Reinício do Windows seguido de abertura pelo atalho.
- Upload de PDFs, indexação, SEM RAG e COM RAG para a mesma pergunta.
- Avaliação humana e exportação CSV.
- Encerramento efetivo de processos próprios e nova abertura.
- Preservação da base após atualização e ausência de PDFs/senhas do grupo no instalador.

Um teste de geração na construção não substitui essa validação. Arquive os dados reais de consumo e registre falhas. Em caso de alerta do Windows para instalador não assinado, siga a política da escola e valide a origem; não desative as proteções do computador. Assinatura do instalador final ainda não foi configurada.

## 6. macOS

O supervisor tem caminhos próprios para macOS (`~/Library/Application Support/AssistenteAcademico`) e foi verificado com o ambiente já instalado. **Ainda não foi criado um instalador autossuficiente `.app/.dmg` para Mac.** Essa distribuição exige preparar runtimes por arquitetura e validar assinatura/notarização. A prioridade desta entrega é o piloto Windows.

## 7. Referências de distribuição

- Python embeddable: https://docs.python.org/3.13/using/windows.html#the-embeddable-package
- Release e SHA-256: https://www.python.org/downloads/release/python-31316/
- Ollama Windows/CLI: https://docs.ollama.com/windows
- Inno Setup: https://jrsoftware.org/isinfo.php
- Microsoft C++ Runtime: https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist

As dependências preservam seus arquivos de licença nas distribuições Python; o modelo offline inclui `MODEL-LICENSE.txt`. A distribuição deve acompanhar as licenças aplicáveis. Confira `BUILD-DEPENDENCIES.json`, `desktop/app.json` e `integrity.json` do pacote gerado antes de publicar uma release.


## Solução de problemas — assinatura do Inno Setup

O fornecedor Authenticode atual é **Pyrsys B.V.**, conforme https://jrsoftware.org/isdl-verify.php . O preparador exige tanto assinatura `Valid` no Windows quanto esse fornecedor no certificado. A versão inicial procurava nomes incorretos; essa verificação foi corrigida em 19/10/2026.

Se a validação continuar falhando, a mensagem informa o estado e o detalhe retornados pelo Windows. Confira data/hora e conectividade para validar os certificados. Não remova a exigência de assinatura válida. Para reaplicar a correção, substitua apenas `desktop/windows/preparar.ps1` e execute novamente `PREPARAR_WINDOWS.cmd`; não é necessário apagar os dados ou o Python já preparado. A verificação Authenticode efetiva precisa ser executada no Windows.


### Correção R2: download salvo como HTML

O endereço legado `https://jrsoftware.org/download.php/is.exe` redirecionou para a página HTML de downloads. Essa página, salva com extensão `.exe`, levou o Authenticode a retornar `UnknownError` com provedor de confiança sem suporte ao formato. O preparador agora baixa a versão fixa 6.7.3 pelo link oficial GitHub, usa outro nome de cache e valida cabeçalhos MZ/PE, SHA-256 publicado e assinatura Authenticode. Não reutiliza o arquivo HTML antigo.

Foi conferido o download real: 10.592.232 bytes; SHA-256 `9c73c3bae7ed48d44112a0f48e66742c00090bdb5bef71d9d3c056c66e97b732`; certificado contendo Pyrsys B.V. A validação de confiança pelo Windows e a instalação continuam pendentes. Testes locais da função PowerShell podem ser executados no Windows com `powershell -NoProfile -ExecutionPolicy Bypass -File desktop/windows/test_preparar.ps1`; esses testes não instalam programas nem usam internet.

### Correção R3: caminho longo na compactação e retomada

Se a preparação concluiu os testes, mas o Inno Setup falhou ao compactar um arquivo do cache Hugging Face, não apague `dist/windows`. No caso observado, o caminho completo tinha 280 caracteres. A compilação agora usa uma unidade temporária criada por `subst`, dentro da mesma sessão do processo, para dar ao Inno Setup 6 um caminho de origem curto. Nenhum modelo é movido ou duplicado. A unidade é removida ao terminar ou falhar.

Para retomar, aplique o novo `desktop/windows/build.py` e o arquivo `FINALIZAR_INSTALADOR.cmd` na **mesma pasta do projeto que contém o pacote preparado**. Abra `FINALIZAR_INSTALADOR.cmd` na raiz. Ele usa `--compile-only`, verifica a integridade dos arquivos e reutiliza o motor, bibliotecas e modelos. Não executa downloads nem refaz inferência. O instalador e todos os `.bin` saem em `dist/windows`.

Não execute novamente a preparação completa para corrigir somente a compactação. Se a preparação não chegou a gerar `integrity.json` ou concluir o teste CPU, a retomada recusa o pacote incompleto. A lógica de alias e integridade foi testada com processos simulados; a compilação final precisa ser confirmada no Windows. Se uma política da escola impedir `subst`, utilize uma pasta de construção curta conforme a orientação do responsável técnico, preservando o pacote original.
