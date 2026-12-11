// Browser preferences never change scientific parameters or stored answers.
const preferenceDefaults={language:'pt-BR',theme:'light',textSize:'normal'};
let preferences={...preferenceDefaults};
try{const saved=JSON.parse(localStorage.getItem('academic-preferences')||'{}');for(const [k,allowed] of Object.entries({language:['pt-BR','en'],theme:['light','dark'],textSize:['normal','large']}))if(allowed.includes(saved[k]))preferences[k]=saved[k];}catch{}
const english={
'Início':'Home','Base Documental':'Documents','Experimento':'Experiment','Banco de Perguntas':'Question bank','Configurações':'Settings','Administração':'Administration','Administração · conectado':'Administration · signed in','Resultados':'Results','Configurações técnicas':'Technical settings','AMBIENTE DE PESQUISA':'RESEARCH ENVIRONMENT','Processamento local':'Local processing','TCC · Ciência da Computação':'Undergraduate research · Computer Science','Assistente':'Local','Acadêmico Local':'Academic Assistant','Assistente Acadêmico Local':'Local Academic Assistant','Experimento com LLM Local e Retrieval-Augmented Generation':'Experiment with a local LLM and Retrieval-Augmented Generation','Investigação de viabilidade · Dados armazenados neste computador':'Feasibility study · Data stored on this computer',
'Preferências pessoais':'Personal preferences','Personalize a interface neste navegador. Os parâmetros do experimento são gerenciados pela administração.':'Customize this browser’s interface. Experiment parameters are managed by administrators.','Idioma e aparência':'Language and appearance','Idioma da interface':'Interface language','Português (Brasil)':'Português (Brasil)','English':'English','Tema':'Theme','Branco':'Light','Escuro':'Dark','Tamanho do texto':'Text size','Padrão':'Default','Ampliado':'Large','Salvar preferências':'Save preferences','Restaurar padrão':'Restore defaults','Preferências salvas neste navegador.':'Preferences saved in this browser.','Preferências restauradas.':'Default preferences restored.','Suas preferências ficam salvas somente neste navegador. Perguntas, respostas e documentos permanecem no idioma original.':'Your preferences are saved only in this browser. Questions, answers and documents stay in their original language.',
'Pesquisa aplicada · TCC 2':'Applied research · Undergraduate project','Sistema experimental desenvolvido para investigar a viabilidade de uma LLM local combinada com RAG na resposta a perguntas científicas fundamentadas em documentos acadêmicos.':'An experimental system investigating the feasibility of a local LLM with RAG for scientific questions grounded in academic documents.','01 / LLM LOCAL':'01 / LOCAL LLM','Conhecimento do modelo':'Model knowledge','Modelo executado no próprio computador.':'Model running on this computer.','02 / RAG':'02 / RAG','Evidências documentais':'Documentary evidence','Recuperação de informações relevantes dos documentos.':'Retrieval of relevant information from documents.','03 / EXPERIMENTO':'03 / EXPERIMENT','Comparação controlada':'Controlled comparison','Comparação entre respostas com e sem RAG.':'Comparison of answers with and without RAG.','Ambiente do experimento':'Experiment environment','Conectado':'Connected','Desconectado':'Disconnected','Disponível':'Available','Indisponível':'Unavailable','Não carregada':'Not loaded','Pronto':'Ready','Pendente':'Pending','Pronto':'Ready',
'Índice FAISS':'FAISS index',
'Do documento à análise':'From documents to analysis','1. Carregue os artigos e processe a base.':'1. Upload papers and process the corpus.','2. Execute a mesma pergunta nas duas condições.':'2. Run the same question in both conditions.','3. Avalie as respostas e exporte os registros.':'3. Evaluate answers and export records.','Abrir experimento':'Open experiment','Preparar base':'Prepare corpus','Nenhuma resposta ou métrica é simulada. Os resultados aparecem somente após a execução de um experimento.':'No answers or metrics are simulated. Results appear only after running an experiment.',
'Protocolo experimental':'Experimental protocol','Uma pergunta, duas condições. Execute os modos sequencialmente e compare os registros sem atribuição automática de qualidade.':'One question, two conditions. Run the modes sequentially and compare records without automatic quality scoring.','Selecionar do banco de perguntas':'Select from the question bank','Escrever uma pergunta':'Write a question','Digite sua pergunta científica':'Enter your scientific question','Digite sua pergunta':'Enter your question','SEM RAG':'WITHOUT RAG','COM RAG':'WITH RAG','Executar experimento':'Run experiment','Executar os dois modos':'Run both modes','Ao executar os dois modos, o modo selecionado será o primeiro.':'When running both modes, the selected mode runs first.','Comparação experimental':'Experimental comparison','Resultados da pergunta atual':'Results for the current question','CONDIÇÃO 01':'CONDITION 01','CONDIÇÃO 02':'CONDITION 02','Execute esta condição para visualizar os dados.':'Run this condition to view data.','Histórico de perguntas e respostas':'Question and answer history','Atualizar histórico':'Refresh history','Registros salvos nesta instalação, compartilhados entre seus usuários. Consultar uma resposta não executa o modelo novamente.':'Records saved in this installation are shared among its users. Viewing an answer does not run the model again.','Buscar nas perguntas e respostas':'Search questions and answers','Modo':'Mode','Todos os modos':'All modes','Mostrar mais':'Show more','Ver resposta completa':'View full answer','Fechar resposta':'Close answer','Pergunta':'Question','Fontes consultadas':'Sources consulted','Nenhum registro corresponde à busca.':'No records match your search.','Ainda não há perguntas respondidas. As próximas execuções concluídas aparecerão aqui.':'No answered questions yet. Completed runs will appear here.',
'Corpus científico':'Scientific corpus','Adicione de 1 a 5 artigos em PDF com texto selecionável. Os documentos permanecem neste computador.':'Add 1 to 5 PDF papers with selectable text. Documents remain on this computer.','Documentos':'Documents','Páginas':'Pages','Chunks no índice':'Indexed chunks','Índice':'Index','Adicionar documentos':'Add documents','Arquivos PDF · até 20 MB por arquivo':'PDF files · up to 20 MB per file','Enviar PDFs':'Upload PDFs','Processar base e criar índice':'Process corpus and create index','Documentos adicionados':'Uploaded documents','Documento':'Document','Tamanho':'Size','Ação':'Action','Remover':'Remove','Nenhum documento adicionado.':'No documents uploaded.',
'Acesso restrito':'Restricted access','Área reservada aos administradores do grupo.':'Area reserved for the group’s administrators.','Senha do grupo':'Group password','Entrar':'Sign in','Sem autenticação, resultados e métricas permanecem bloqueados.':'Results and metrics require authentication.','Acesso do grupo':'Group access','Você está conectado como administrador.':'You are signed in as an administrator.','Dados da pesquisa':'Research data','Abrir resultados':'Open results','Sair da administração':'Sign out','Saia desta sessão antes de disponibilizar este navegador aos alunos.':'Sign out before making this browser available to students.'
};
Object.assign(english,{"Consumo atual do assistente": "Current assistant resource usage", "Aguardando medição…": "Waiting for a measurement…", "RAM dos processos (RSS)": "Process RAM (RSS)", "CPU dos processos": "Process CPU", "CPU do computador": "Computer CPU", "RAM disponível no computador": "Available computer RAM", "Componente": "Component", "RAM atual (MiB)": "Current RAM (MiB)", "CPU atual (%)": "Current CPU (%)", "API local": "Local API", "Embeddings (quando ativo)": "Embeddings (when active)", "Ollama (instâncias locais)": "Ollama (local instances)", "Iniciador (quando ativo)": "Launcher (when active)", "Leitura parcial: alguns processos não puderam ser consultados.": "Partial measurement: some processes could not be read.", "A CPU precisa de duas leituras consecutivas; novos processos entram na próxima atualização.": "CPU requires two consecutive measurements; new processes are included in the next update.", "Não foi possível atualizar o consumo. Tentando novamente…": "Could not update resource usage. Retrying…", "Este painel mostra o consumo atual. As métricas de cada experimento continuam registradas nos resultados.": "This panel shows current usage. Per-experiment metrics remain recorded in results.", "Atualiza a cada 2 segundos enquanto esta seção estiver visível. CPU: percentual da capacidade total dos processadores lógicos, de 0 a 100%. RAM: soma de RSS, que pode contar memória compartilhada mais de uma vez. Não inclui o navegador nem memória de GPU. Ollama inclui todas as instâncias locais detectadas.": "Updates every 2 seconds while this section is visible. CPU: percentage of total logical processor capacity, from 0 to 100%. RAM: summed RSS, which can count shared memory more than once. Excludes the browser and GPU memory. Ollama includes all detected local instances."});
Object.assign(english,{
'🟡 Conexão limitada':'🟡 Limited connection','🔴 Sem internet':'🔴 Offline','🟢 Preparação/Internet disponível':'🟢 Preparation / Internet available','Não criado / desatualizado':'Not created / outdated',
'Instrumento de coleta':'Research instrument','15 perguntas iniciais: 5 factuais, 5 de síntese e 5 interpretativas. Adapte-as aos documentos e preencha as referências antes da coleta.':'15 initial questions: 5 factual, 5 synthesis and 5 interpretive. Adapt them to your documents and complete references before data collection.',
'Cadastrar pergunta':'Add question','Categoria':'Category','Página de referência':'Reference page','Resposta esperada':'Expected answer','Documento de referência':'Reference document','Observações':'Notes','Salvar pergunta':'Save question','Limpar formulário':'Clear form','Ações':'Actions','Referência e resposta esperada':'Reference and expected answer','Não preenchida':'Not provided','Usar':'Use','Editar':'Edit','Excluir':'Delete','Factual':'Factual','Síntese':'Synthesis','Interpretativa':'Interpretive','Editar pergunta':'Edit question',
'Histórico indisponível no momento.':'History is currently unavailable.','Execução registrada.':'Run saved.','Documentos adicionados. Processe a base.':'Documents uploaded. Process the corpus.','Índice criado. A base está pronta.':'Index created. The corpus is ready.','Extraindo textos e gerando embeddings localmente. Aguarde…':'Extracting text and generating embeddings locally. Please wait…','Não foi possível carregar':'Unable to load','Tentar novamente':'Try again'
});
function translateText(key){
 if(english[key])return english[key];
 const patterns=[[/^(\d+) registro\(s\) encontrado\(s\)$/,'$1 record(s) found'],[/^Fontes consultadas \((\d+)\)$/,'Sources consulted ($1)'],[/^Página (\d+)$/,'Page $1'],[/^Perguntas cadastradas \((\d+)\)$/,'Saved questions ($1)'],[/^(\d+) documento\(s\)$/,'$1 document(s)'],[/^Executando (COM RAG|SEM RAG) localmente. Aguarde a conclusão…$/,'Running $1 locally. Please wait…']];
 for(const [pattern,replacement] of patterns)if(pattern.test(key))return key.replace(pattern,replacement).replace('COM RAG','WITH RAG').replace('SEM RAG','WITHOUT RAG');
 return key;
}
const originals=new WeakMap();
const translationObserver=new MutationObserver(records=>{
 translationObserver.disconnect();
 try{
  const roots=new Set();
  for(const mutation of records){
   if(mutation.type==='characterData')roots.add(mutation.target);
   else for(const node of mutation.addedNodes)roots.add(node);
  }
  for(const root of roots)if(root.isConnected)translateInterface(root);
 }finally{observeTranslations();}
});
function observeTranslations(){translationObserver.observe(document.body,{subtree:true,childList:true,characterData:true});}
function translateInterface(root=document.body){
 if(root.nodeType===1){
  const options=root.matches('option:not([value])')?[root]:root.querySelectorAll('option:not([value])');
  options.forEach(option=>option.setAttribute('value',option.textContent));
 }
 function translateNode(node){
  if(!node.parentElement||node.parentElement.closest('script,style,textarea,.answer,[data-original-content]'))return;
  const old=originals.get(node),current=node.textContent;
  const source=old&&current===old.output?old.source:current;
  const key=source.trim(),translated=preferences.language==='en'?translateText(key):key;
  const output=source.replace(key,translated);
  originals.set(node,{source,output});if(current!==output)node.textContent=output;
 }
 if(root.nodeType===3){translateNode(root);return;}
 if(root.nodeType!==1)return;
 const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let node;
 while(node=walker.nextNode())translateNode(node);
}
function applyPreferences(){
 document.documentElement.lang=preferences.language;
 document.documentElement.dataset.theme=preferences.theme;
 document.documentElement.dataset.textSize=preferences.textSize;
 translateInterface();
}
observeTranslations();
applyPreferences();
async function userConfig(){
 app.innerHTML=heading('Preferências pessoais','Configurações','Personalize a interface neste navegador. Os parâmetros do experimento são gerenciados pela administração.')+`<section class="card preferences-card"><h2>Idioma e aparência</h2><form id="preferences-form"><div class="grid two"><label>Idioma da interface<select name="language"><option value="pt-BR">Português (Brasil)</option><option value="en">English</option></select></label><label>Tema<select name="theme"><option value="light">Branco</option><option value="dark">Escuro</option></select></label><label>Tamanho do texto<select name="textSize"><option value="normal">Padrão</option><option value="large">Ampliado</option></select></label></div><div class="actions"><button class="primary">Salvar preferências</button><button type="button" id="preferences-reset">Restaurar padrão</button></div><p class="note">Suas preferências ficam salvas somente neste navegador. Perguntas, respostas e documentos permanecem no idioma original.</p></form></section>`;
 const form=document.querySelector('#preferences-form');for(const k of ['language','theme','textSize'])form.elements[k].value=preferences[k];
 function savePreferences(){
  preferences={language:form.elements.language.value,theme:form.elements.theme.value,textSize:form.elements.textSize.value};
  applyPreferences();
  try{localStorage.setItem('academic-preferences',JSON.stringify(preferences));return true;}
  catch{notice('Preferências aplicadas, mas o navegador não permitiu salvá-las.');return false;}
 }
 for(const key of ['language','theme','textSize'])form.elements[key].onchange=savePreferences;
 form.onsubmit=e=>{e.preventDefault();if(savePreferences())notice('Preferências salvas neste navegador.');};
 document.querySelector('#preferences-reset').onclick=()=>{try{localStorage.removeItem('academic-preferences');preferences={...preferenceDefaults};applyPreferences();userConfig();notice('Preferências restauradas.');}catch{notice('O navegador não permitiu restaurar as preferências.');}};
}
