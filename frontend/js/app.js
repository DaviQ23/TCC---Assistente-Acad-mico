let administrator=false;
let adminMenuExpanded=true;
const app=document.querySelector('#app');
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=(v,d=2)=>v==null?'Não disponível':Number(v).toLocaleString('pt-BR',{maximumFractionDigits:d});
const modes={com_rag:'COM RAG',sem_rag:'SEM RAG'};
let questionDraft='', selectedQuestion='', pair=null, comparison={}, editingQuestion=null, busy=false;
const criteria={correctness:'Correção factual',relevance:'Relevância',completeness:'Completude',grounding:'Fundamentação nos documentos',clarity:'Clareza'};

const connectivityLabels={preparation:'🟢 Preparação/Internet disponível',limited:'🟡 Conexão limitada',offline:'🔴 Sem internet'};
let connectivity=localStorage.getItem('connectivity')||(!navigator.onLine?'offline':'limited');
if(!navigator.onLine)connectivity='offline';
let connectivityNote=localStorage.getItem('connectivityNote')||'';
function updateConnectivity(){document.querySelector('#connectivity-tag').textContent=connectivityLabels[connectivity];}
window.addEventListener('offline',()=>{connectivity='offline';localStorage.setItem('connectivity',connectivity);updateConnectivity();});
window.addEventListener('online',()=>notice('Rede detectada pelo navegador. Peça à administração para conferir a condição de conectividade.'));
updateConnectivity();

async function api(path,options={}){let r;try{r=await fetch('/api'+path,options);}catch(error){throw Error('Não foi possível comunicar com o servidor local. Confira se o terminal continua executando o sistema e tente novamente. A ausência de internet não impede o acesso local.');}if(!r.ok){let error=await r.json().catch(()=>({detail:'Falha no servidor'}));throw Error(typeof error.detail==='string'?error.detail:JSON.stringify(error.detail));}return r.json();}
async function streamExperiment(data,onText){
 let response;try{response=await fetch('/api/experiment/stream',json(data));}catch{throw Error('Não foi possível comunicar com o servidor local. Confira se ele continua em execução.');}
 if(!response.ok){const error=await response.json().catch(()=>({detail:'Falha no servidor local'}));throw Error(error.detail);}
 if(!response.body)throw Error('Este navegador não disponibilizou o fluxo de resposta.');
 const reader=response.body.getReader(),decoder=new TextDecoder();let buffer='',record=null;
 function event(line){if(!line.trim())return;const message=JSON.parse(line);if(message.type==='token')onText(message.text);else if(message.type==='result')record=message.record;else if(message.type==='error')throw Error(message.detail);}
 try{
  while(true){const {value,done}=await reader.read();buffer+=decoder.decode(value||new Uint8Array(),{stream:!done});let newline;while((newline=buffer.indexOf('\n'))>=0){event(buffer.slice(0,newline));buffer=buffer.slice(newline+1);}if(done)break;}
  if(buffer.trim())event(buffer);
  if(!record)throw Error('Geração interrompida. O texto parcial não representa uma execução concluída.');
  return record;
 }finally{await reader.cancel().catch(()=>{});reader.releaseLock();}
}
const json=(data,method='POST')=>({method,headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
function notice(message){const n=document.querySelector('#notice');n.textContent=message;n.style.display='block';clearTimeout(notice.timer);notice.timer=setTimeout(()=>n.style.display='none',7000);}
async function action(button,fn){if(busy)return;busy=true;if(button)button.disabled=true;try{await fn();}catch(e){notice(e.message);}finally{busy=false;if(button)button.disabled=false;}}
function heading(k,title,text){return `<div class="eyebrow">${k}</div><h1>${title}</h1><p class="subtitle">${text}</p>`;}
function badge(ok,yes,no){return `<span class="pill ${ok?'ok':''}">${ok?yes:no}</span>`;}
async function home(){const s=await api('/status');app.innerHTML=heading('Pesquisa aplicada · TCC 2','Assistente Acadêmico Local','Sistema experimental desenvolvido para investigar a viabilidade de uma LLM local combinada com RAG na resposta a perguntas científicas fundamentadas em documentos acadêmicos.')+`
<div class="grid">${[['01 / LLM LOCAL','Conhecimento do modelo','Modelo executado no próprio computador.'],['02 / RAG','Evidências documentais','Recuperação de informações relevantes dos documentos.'],['03 / EXPERIMENTO','Comparação controlada','Comparação entre respostas com e sem RAG.']].map(x=>`<article class="card"><span class="icon">${x[0]}</span><h2>${x[1]}</h2><p>${x[2]}</p></article>`).join('')}</div>
<div class="grid two"><section class="card"><h2>Ambiente do experimento</h2><div class="status">Ollama ${badge(s.ollama,'Conectado','Desconectado')}</div><div class="status">${esc(s.model)} ${badge(s.model_available,'Disponível','Indisponível')}</div><div class="status">Base documental ${badge(s.documents,`${s.documents} documento(s)`,'Não carregada')}</div><div class="status">Índice FAISS ${badge(s.index.ready,'Pronto','Não criado / desatualizado')}</div></section><section class="card"><h2>Do documento à análise</h2><p>1. Carregue os artigos e processe a base.</p><p>2. Execute a mesma pergunta nas duas condições.</p><p>3. Avalie as respostas e exporte os registros.</p><div class="actions"><a class="button primary" href="#experimento">Abrir experimento</a><a class="button" href="#documentos">Preparar base</a></div></section></div><div class="note">Nenhuma resposta ou métrica é simulada. Os resultados aparecem somente após a execução de um experimento.</div>`;}
async function documents(){const [docs,s,c]=await Promise.all([api('/documents'),api('/status'),administrator?api('/config'):Promise.resolve(null)]);app.innerHTML=heading('Corpus científico','Base Documental','Adicione de 1 a 5 artigos em PDF com texto selecionável. Os documentos permanecem neste computador.')+`<div class="grid four">${[['Documentos',docs.length],['Páginas',docs.reduce((a,d)=>a+d.pages,0)],['Chunks no índice',s.index.chunks],['Índice',s.index.ready?'Pronto':'Pendente']].map(x=>`<div class="card"><small>${x[0]}</small><span class="metric">${x[1]}</span></div>`).join('')}</div><section class="card"><h2>Adicionar documentos</h2><label for="pdfs">Arquivos PDF · até 20 MB por arquivo</label><input id="pdfs" type="file" accept="application/pdf,.pdf" multiple><div class="actions"><button id="upload" class="primary">Enviar PDFs</button><button id="process">Processar base e criar índice</button></div>${c?`<p><small>Embedding: ${esc(c.settings.embedding)} · ${c.settings.chunk_size} palavras por chunk · sobreposição de ${c.settings.overlap} palavras.</small></p>`:''}<div id="processing" role="status"></div></section><section class="card"><h2>Documentos adicionados</h2>${docs.length?`<div class="table-wrap"><table><thead><tr><th>Documento</th><th>Páginas</th><th>Tamanho</th><th>Ação</th></tr></thead><tbody>${docs.map(d=>`<tr><td>${esc(d.name)}${d.empty_pages?`<br><small>${d.empty_pages} página(s) sem texto extraído</small>`:''}</td><td>${d.pages}</td><td>${fmt(d.bytes/1024)} KB</td><td><button class="danger" data-remove="${d.id}">Remover</button></td></tr>`).join('')}</tbody></table></div>`:'<div class="empty">Nenhum documento adicionado.</div>'}</section>`;
document.querySelector('#upload').onclick=e=>action(e.target,async()=>{const files=[...document.querySelector('#pdfs').files];if(!files.length)throw Error('Selecione um PDF');for(const file of files){let data=new FormData();data.append('file',file);await api('/documents/upload',{method:'POST',body:data});}await documents();notice('Documentos adicionados. Processe a base.');});
document.querySelector('#process').onclick=e=>action(e.target,async()=>{document.querySelector('#processing').textContent='Extraindo textos e gerando embeddings localmente. Aguarde…';try{await api('/documents/process',{method:'POST'});await documents();notice('Índice criado. A base está pronta.');}catch(error){const p=document.querySelector('#processing');if(p)p.textContent=error.message;throw error;}});
app.querySelectorAll('[data-remove]').forEach(b=>b.onclick=()=>{if(confirm('Remover este documento? Será necessário reprocessar a base.'))action(b,async()=>{await api('/documents/'+b.dataset.remove,{method:'DELETE'});await documents();});});}
function studentResultCard(r){return `<small>${esc(new Date(r.date).toLocaleString('pt-BR'))} · ${esc(modes[r.mode]||r.mode)}</small><p><strong>Pergunta</strong><br><span data-original-content>${esc(r.question)}</span></p><div class="answer">${esc(r.answer)}</div>${r.sources?.length?`<details><summary>Fontes consultadas (${r.sources.length})</summary>${r.sources.map((source,i)=>`<div class="source"><h3>[F${i+1}] ${esc(source.document)}</h3><small>Página ${esc(source.page)}</small><p data-original-content>${esc(source.text)}</p></div>`).join('')}</details>`:''}`;}
function updateAdminMenu(){
 const parent=document.querySelector('nav a[href="#administracao"]');
 const submenu=document.querySelector('#admin-submenu');
 const expanded=administrator&&adminMenuExpanded;
 document.querySelectorAll('nav .nav-subitem').forEach(link=>link.hidden=!administrator);
 submenu.hidden=!administrator;
 submenu.classList.toggle('is-open',expanded);
 submenu.inert=!expanded;
 submenu.setAttribute('aria-hidden',String(!expanded));
 if(administrator){parent.setAttribute('aria-expanded',String(expanded));parent.setAttribute('aria-controls',submenu.id);}
 else{parent.removeAttribute('aria-expanded');parent.removeAttribute('aria-controls');}
}
document.querySelector('nav a[href="#administracao"]').addEventListener('click',event=>{
 if(!administrator)return;
 if(busy){event.preventDefault();notice('Aguarde a operação atual antes de navegar.');return;}
 adminMenuExpanded=!adminMenuExpanded;
 updateAdminMenu();
});
async function syncSession(){
 const state=await api('/auth/session');
 if(administrator!==state.admin){adminMenuExpanded=true;comparison={};pair=null;if(!state.admin){if(selectedQuestion)questionDraft='';selectedQuestion='';}}
 administrator=state.admin;
 updateAdminMenu();
 document.querySelector('nav a[href="#administracao"]').textContent=administrator?'Administração · conectado':'Administração';
 return state;
}
async function administration(){
 const state=await syncSession();
 if(state.admin){
  app.innerHTML=heading('Acesso do grupo','Administração','Você está conectado como administrador.')+`<section class="card"><h2>Dados da pesquisa</h2><p>Resultados, métricas, avaliações e exportação estão disponíveis nesta sessão.</p><div class="actions"><a class="button primary" href="#resultados">Abrir resultados</a><a class="button" href="#parametros">Configurações técnicas</a><a class="button" href="#perguntas">Banco de Perguntas</a><button id="admin-logout">Sair da administração</button></div><p class="note">Saia desta sessão antes de disponibilizar este navegador aos alunos.</p></section>`;
  document.querySelector('#admin-logout').onclick=()=>action(document.querySelector('#admin-logout'),async()=>{await api('/auth/logout',{method:'POST'});administrator=false;comparison={};pair=null;await syncSession();await administration();});return;
 }
 app.innerHTML=heading('Acesso restrito','Administração','Área reservada aos administradores do grupo.')+`<section class="card">${state.configured?`<form id="admin-login"><label for="admin-password">Senha do grupo</label><input id="admin-password" type="password" autocomplete="current-password" required maxlength="1024"><div class="actions"><button class="primary">Entrar</button></div><p id="admin-error" role="alert"></p></form>`:'<h2>Configure o primeiro acesso</h2><p>No terminal da pasta do projeto, execute <code>.venv/bin/python configurar_admin.py</code> e defina uma senha para o grupo. Depois atualize esta página.</p>'}<p class="muted">Sem autenticação, resultados e métricas permanecem bloqueados.</p></section>`;
 const form=document.querySelector('#admin-login');if(form)form.onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{try{await api('/auth/login',json({password:document.querySelector('#admin-password').value}));await syncSession();await administration();}catch(error){document.querySelector('#admin-error').textContent=error.message;document.querySelector('#admin-password').value='';}});};
}

function resultCard(r){if(r && (!administrator || !r.settings))return studentResultCard(r);if(!r)return '<div class="empty">Execute esta condição para visualizar os dados.</div>';return `<small>${new Date(r.date).toLocaleString('pt-BR')} · ${esc(r.model)}</small><p><strong>Pergunta</strong><br><span data-original-content>${esc(r.question)}</span></p><div class="answer">${esc(r.answer)}</div><div class="grid two" style="margin-top:24px"><div><small>Tempo total</small><strong class="metric">${fmt(r.total_seconds)} s</strong></div><div><small>Pico RSS do backend</small><strong class="metric">${fmt(r.backend_peak_mb)} MB</strong></div></div><details><summary>Métricas e configurações</summary><p>Geração: ${fmt(r.generation_seconds)} s<br>Primeiro token (requisição Ollama): ${fmt(r.ttft_seconds)} s<br>Tokens: ${fmt(r.tokens,0)} · Tokens/s: ${fmt(r.tokens_per_second)}<br>Pico RSS backend + encoder: ${fmt(r.backend_with_encoder_peak_mb)} MB<br>Pico RSS Ollama: ${fmt(r.ollama_peak_mb)} MB<br>Conectividade declarada: ${esc(connectivityLabels[r.connectivity]||r.connectivity)}<br>Sinal de rede do navegador: ${r.browser_online===true?'online':r.browser_online===false?'offline':'Não registrado'}<br>Temperatura: ${r.settings.temperature} · Seed: ${r.settings.seed}<br>Top-K: ${r.mode==='com_rag'?r.settings.top_k:'Não se aplica'} · Chunks: ${r.chunks}</p></details>${r.sources.length?`<details open><summary>Fontes recuperadas (${r.sources.length})</summary>${r.sources.map((s,i)=>`<div class="source"><h3>[F${i+1}] ${esc(s.document)}</h3><small>Página ${s.page} · Similaridade ${fmt(s.similarity,3)}</small><p>${esc(s.text)}</p></div>`).join('')}</details>`:''}<div class="actions"><button data-evaluate="${r.id}">Avaliar resposta</button></div>`;}
function historySection(){return `<section class="card" aria-labelledby="history-title"><div class="section-head"><h2 id="history-title">Histórico de perguntas e respostas</h2><button id="history-refresh" type="button">Atualizar histórico</button></div><p class="muted">Registros salvos nesta instalação, compartilhados entre seus usuários. Consultar uma resposta não executa o modelo novamente.</p><div class="grid two"><label for="history-search">Buscar nas perguntas e respostas<input id="history-search" type="search" placeholder="Digite um assunto ou parte da resposta"></label><label for="history-mode">Modo<select id="history-mode"><option value="">Todos os modos</option><option value="com_rag">COM RAG</option><option value="sem_rag">SEM RAG</option></select></label></div><p id="history-count" role="status"></p><div id="history-list"></div><div class="actions"><button id="history-more" type="button" hidden>Mostrar mais</button></div></section>`;}
async function setupHistory(){
 const list=document.querySelector('#history-list');if(!list)return;
 let records=[],total=0,requestId=0,detailId=0,searchTimer;
 const search=document.querySelector('#history-search'),mode=document.querySelector('#history-mode'),more=document.querySelector('#history-more'),refresh=document.querySelector('#history-refresh');
 function render(){
  document.querySelector('#history-count').textContent=`${total} registro(s) encontrado(s)`;
  list.innerHTML=records.length?records.map(r=>`<article class="source"><small>${esc(new Date(r.date).toLocaleString('pt-BR'))} · ${esc(modes[r.mode]||r.mode)} · ${esc(r.model)}</small><h3 data-original-content>${esc(r.question)}</h3><p data-original-content>${esc(r.answer_preview)}${r.answer_length>220?'…':''}</p><button type="button" data-history-open="${esc(r.id)}" aria-expanded="false">Ver resposta completa</button></article>`).join(''):`<div class="empty">${total?'Nenhum registro corresponde à busca.':'Ainda não há perguntas respondidas para esta busca.'}</div>`;
  more.hidden=records.length>=total;
  list.querySelectorAll('[data-history-open]').forEach(button=>button.onclick=async()=>{
   const current=++detailId;button.disabled=true;
   try{
    const record=await api('/history/'+encodeURIComponent(button.dataset.historyOpen));
    if(current!==detailId||!button.isConnected)return;
    document.querySelector('#history-detail')?.remove();
    list.querySelectorAll('[data-history-open]').forEach(item=>{item.setAttribute('aria-expanded','false');item.removeAttribute('aria-controls');});
    const detail=document.createElement('section');detail.id='history-detail';detail.tabIndex=-1;detail.setAttribute('aria-label','Resposta do histórico');
    button.closest('article').append(detail);button.setAttribute('aria-expanded','true');button.setAttribute('aria-controls',detail.id);
    detail.innerHTML=`<div class="card"><div class="section-head"><h2>Resposta salva · ${esc(modes[record.mode]||record.mode)}</h2><button type="button" id="history-close">Fechar resposta</button></div>${resultCard(record)}</div>`;
    bindEvaluation();detail.focus({preventScroll:true});button.closest('article').scrollIntoView({behavior:'auto',block:'start'});
    detail.querySelector('#history-close').onclick=()=>{detail.remove();button.setAttribute('aria-expanded','false');button.removeAttribute('aria-controls');button.focus({preventScroll:true});};
   }catch(error){if(button.isConnected)notice(error.message);}finally{button.disabled=false;}
  });
 }
 async function reload(append=false){
  const current=++requestId;++detailId;
  refresh.disabled=true;more.disabled=true;
  const params=new URLSearchParams({offset:append?records.length:0,limit:10,search:search.value.trim(),mode:mode.value});
  try{
   const page=await api('/history/page?'+params);
   if(current!==requestId||!list.isConnected)return;
   records=append?records.concat(page.items):page.items;total=page.total;render();
  }catch(error){if(current===requestId&&list.isConnected){document.querySelector('#history-count').textContent='Histórico indisponível no momento.';notice(error.message);}}
  finally{if(current===requestId){refresh.disabled=false;more.disabled=false;}}
 }
 search.oninput=()=>{clearTimeout(searchTimer);++requestId;++detailId;searchTimer=setTimeout(()=>{if(list.isConnected)reload();},250);};
 mode.onchange=()=>{clearTimeout(searchTimer);reload();};
 more.onclick=()=>reload(true);refresh.onclick=()=>{clearTimeout(searchTimer);reload();};
 await reload();
}

async function experiment(){app.innerHTML=heading('Protocolo experimental','Experimento','Uma pergunta, duas condições. Execute os modos sequencialmente e compare os registros sem atribuição automática de qualidade.')+`<section class="card"><label for="question">Digite sua pergunta</label><textarea id="question" placeholder="Quais são os principais benefícios da utilização de redes neurais artificiais no processamento de linguagem natural?">${esc(questionDraft)}</textarea><div class="actions"><label><input type="radio" name="mode" value="sem_rag" checked> SEM RAG</label><label><input type="radio" name="mode" value="com_rag"> COM RAG</label><button class="primary" id="run">Executar experimento</button><button id="both">Executar os dois modos</button></div><p class="muted"><small>Ao executar os dois modos, o modo selecionado será o primeiro.</small></p><p id="running" role="status" class="muted"></p></section><div class="section-head"><h2>Comparação experimental</h2><small>Resultados da pergunta atual</small></div><div class="grid two"><section class="card"><span class="icon">CONDIÇÃO 01</span><h2>SEM RAG</h2><div id="without">${resultCard(comparison.sem_rag)}</div></section><section class="card"><span class="icon">CONDIÇÃO 02</span><h2>COM RAG</h2><div id="with">${resultCard(comparison.com_rag)}</div></section></div>${historySection()}<section id="evaluation"></section>`;
const qfield=document.querySelector('#question');qfield.oninput=()=>{questionDraft=qfield.value;selectedQuestion='';};
async function execute(button,both){await action(button,async()=>{const q=qfield.value.trim();if(q.length<5)throw Error('Digite uma pergunta com pelo menos 5 caracteres.');questionDraft=q;if(both||Object.values(comparison).some(r=>r.question!==q)){comparison={};pair=null;}pair=pair||crypto.randomUUID();document.querySelector('#with').innerHTML=resultCard(comparison.com_rag);document.querySelector('#without').innerHTML=resultCard(comparison.sem_rag);const order=document.querySelector('[name=mode]:checked').value;const sequence=both?[order,order==='com_rag'?'sem_rag':'com_rag']:[document.querySelector('[name=mode]:checked').value];document.querySelector('#run').disabled=true;document.querySelector('#both').disabled=true;qfield.disabled=true;try{for(const mode of sequence){document.querySelector('#running').textContent=`Executando ${modes[mode]} localmente. Aguarde a conclusão…`;const output=document.querySelector(mode==='com_rag'?'#with':'#without');output.innerHTML='<small>Gerando resposta…</small><div class="answer" aria-live="off"></div>';
const answer=output.querySelector('.answer');let partial='',frame=null;
const paint=()=>{answer.textContent=partial;frame=null;};
let r;try{r=await streamExperiment({question:q,mode,pair_id:pair,question_id:selectedQuestion||null,connectivity,browser_online:navigator.onLine,connectivity_note:connectivityNote},text=>{partial+=text;if(frame===null)frame=requestAnimationFrame(paint);});}
catch(error){output.querySelector('small').textContent='Geração interrompida — texto parcial não registrado.';throw error;}
finally{if(frame!==null)cancelAnimationFrame(frame);paint();}comparison[mode]=r;document.querySelector(mode==='com_rag'?'#with':'#without').innerHTML=resultCard(r);bindEvaluation();await setupHistory();}notice('Execução registrada.');}finally{document.querySelector('#running').textContent='';document.querySelector('#run').disabled=false;document.querySelector('#both').disabled=false;qfield.disabled=false;}});}
document.querySelector('#run').onclick=e=>execute(e.target,false);document.querySelector('#both').onclick=e=>execute(e.target,true);bindEvaluation();await setupHistory();}
function bindEvaluation(){app.querySelectorAll('[data-evaluate]').forEach(b=>b.onclick=()=>action(b,async()=>{const r=await api('/experiments/'+encodeURIComponent(b.dataset.evaluate));const e=r.evaluation||{};const target=b.closest('[data-result-detail]')?.querySelector('[data-inline-evaluation]')||document.querySelector('#evaluation');target.innerHTML=`<div class="card"><h2>Avaliação humana · ${modes[r.mode]}</h2><p>${esc(r.question)}</p><form id="eval-form"><div class="field"><label>Avaliador<input name="evaluator" required value="${esc(e.evaluator||'')}"></label></div><div class="grid two">${Object.entries(criteria).map(([k,v])=>`<label>${v}<select name="${k}" required><option value="">Selecione uma nota</option>${[1,2,3,4,5].map(n=>`<option ${e[k]===n?'selected':''}>${n}</option>`).join('')}</select></label>`).join('')}</div><label>Observações<textarea name="notes">${esc(e.notes||'')}</textarea></label><small>1 = muito insatisfatório · 5 = muito satisfatório. Uma avaliação por execução; salvar novamente substitui a anterior.</small><div class="actions"><button class="primary">Salvar avaliação</button></div></form></div>`;target.scrollIntoView({behavior:'smooth'});document.querySelector('#eval-form').onsubmit=ev=>{ev.preventDefault();action(ev.submitter,async()=>{const data=Object.fromEntries(new FormData(ev.target));for(const k in criteria)data[k]=Number(data[k]);await api('/evaluation',json({...data,experiment_id:r.id}));notice('Avaliação salva.');});};}));}
async function questions(){const qs=await api('/questions');app.innerHTML=heading('Instrumento de coleta','Banco de Perguntas','15 perguntas iniciais: 5 factuais, 5 de síntese e 5 interpretativas. Adapte-as aos documentos e preencha as referências antes da coleta.')+`<section class="card"><h2 id="question-form-title">Cadastrar pergunta</h2><form id="q-form"><label>Pergunta<textarea name="question" required minlength="5"></textarea></label><div class="grid two"><label>Categoria<select name="category"><option>Factual</option><option>Síntese</option><option>Interpretativa</option></select></label><label>Página de referência<input name="reference_page" type="number" min="1"></label><label class="wide">Resposta esperada<textarea name="expected_answer"></textarea></label><label>Documento de referência<input name="reference_document"></label><label>Observações<input name="notes"></label></div><button class="primary">Salvar pergunta</button> <button type="button" id="cancel-edit">Limpar formulário</button></form></section><section class="card"><h2>Perguntas cadastradas (${qs.length})</h2><div class="table-wrap"><table><thead><tr><th>Categoria</th><th>Pergunta</th><th>Ações</th></tr></thead><tbody>${qs.map(q=>`<tr><td>${esc(q.category)}</td><td class="question">${esc(q.question)}<details><summary>Referência e resposta esperada</summary><p>${esc(q.expected_answer||'Não preenchida')}</p><small>${esc(q.reference_document)} ${q.reference_page?'· p. '+q.reference_page:''}</small><p>${esc(q.notes)}</p></details></td><td><button data-use="${esc(q.id)}">Usar</button> <button data-edit="${esc(q.id)}">Editar</button> <button class="danger" data-delete="${esc(q.id)}">Excluir</button></td></tr>`).join('')}</tbody></table></div></section>`;editingQuestion=null;const form=document.querySelector('#q-form');form.onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{let data=Object.fromEntries(new FormData(form));data.reference_page=data.reference_page?Number(data.reference_page):null;await api('/questions'+(editingQuestion?'/'+encodeURIComponent(editingQuestion):''),json(data,editingQuestion?'PUT':'POST'));await questions();notice('Pergunta salva.');});};document.querySelector('#cancel-edit').onclick=()=>{editingQuestion=null;form.reset();document.querySelector('#question-form-title').textContent='Cadastrar pergunta';};app.querySelectorAll('[data-use]').forEach(b=>b.onclick=()=>{selectedQuestion=b.dataset.use;questionDraft=qs.find(q=>q.id===selectedQuestion).question;comparison={};location.hash='experimento';});app.querySelectorAll('[data-edit]').forEach(b=>b.onclick=()=>{const q=qs.find(q=>q.id===b.dataset.edit);editingQuestion=q.id;for(const k of ['question','category','reference_page','expected_answer','reference_document','notes'])form.elements[k].value=q[k]??'';document.querySelector('#question-form-title').textContent='Editar pergunta';form.scrollIntoView();});app.querySelectorAll('[data-delete]').forEach(b=>b.onclick=()=>{if(confirm('Excluir esta pergunta?'))action(b,async()=>{await api('/questions/'+encodeURIComponent(b.dataset.delete),{method:'DELETE'});await questions();});});}
function chart(title,rows,unit=''){const max=Math.max(...rows.map(x=>x.value||0),1);return `<div class="card"><h2>${title}</h2>${rows.map(r=>`<div class="bar-row">${esc(r.label)} · ${r.value==null?'Sem dados':fmt(r.value)+' '+unit} <small>(n=${r.n})</small><div class="bar"><span style="width:${(r.value||0)/max*100}%"></span></div></div>`).join('')}</div>`;}
async function results(){const records=await api('/results/summary');app.innerHTML=heading('Registros e análise','Resultados','Métricas observadas e avaliações humanas. As médias refletem somente os registros selecionados pelos filtros.')+`<section class="card"><div class="grid"><label>Buscar pergunta<input id="search" placeholder="Texto da pergunta"></label><label>Modo<select id="filter-mode"><option value="">Todos</option><option value="sem_rag">SEM RAG</option><option value="com_rag">COM RAG</option></select></label><label>Modelo<select id="filter-model"><option value="">Todos</option>${[...new Set(records.map(r=>r.model))].map(m=>`<option>${esc(m)}</option>`).join('')}</select></label></div><a class="button primary" href="/api/results/export">Exportar todos os registros em CSV</a></section><div id="charts" class="grid two"></div><section class="card"><div id="table"></div></section><section id="evaluation"></section>`;
function render(){const search=document.querySelector('#search').value.toLowerCase(),mode=document.querySelector('#filter-mode').value,model=document.querySelector('#filter-model').value;const rows=records.filter(r=>r.question.toLowerCase().includes(search)&&(!mode||r.mode===mode)&&(!model||r.model===model));function average(key,evaluation=false){return Object.entries(modes).map(([m,label])=>{const values=rows.filter(r=>r.mode===m).map(r=>evaluation?r.evaluation?.[key]:r[key]).filter(v=>v!=null);return{label,value:values.length?values.reduce((a,b)=>a+b,0)/values.length:null,n:values.length};});}document.querySelector('#charts').innerHTML=chart('Tempo total médio',average('total_seconds'),'s')+chart('Pico RSS médio · backend',average('backend_peak_mb'),'MB')+chart('Pico RSS médio · backend + encoder',average('backend_with_encoder_peak_mb'),'MB')+chart('Pico RSS médio · Ollama',average('ollama_peak_mb'),'MB')+chart('Notas médias dos avaliadores',Object.entries(modes).map(([m,label])=>{const values=rows.filter(r=>r.mode===m&&r.evaluation).map(r=>Object.keys(criteria).reduce((a,k)=>a+r.evaluation[k],0)/5);return{label,value:values.length?values.reduce((a,b)=>a+b,0)/values.length:null,n:values.length};}))+Object.entries(criteria).map(([k,v])=>chart(v,average(k,true),'/ 5')).join('');document.querySelector('#table').innerHTML=rows.length?`<h2>Execuções (${rows.length})</h2><div class="table-wrap"><table><thead><tr><th>Data</th><th>Pergunta</th><th>Modo / Modelo</th><th>Conexão declarada</th><th>Tempo</th><th>RSS backend</th><th>Top-K</th><th>Ações</th></tr></thead><tbody>${rows.map(r=>`<tr><td>${new Date(r.date).toLocaleString('pt-BR')}</td><td class="question">${esc(r.question)}</td><td>${modes[r.mode]}<br><small>${esc(r.model)}</small></td><td>${esc(connectivityLabels[r.connectivity]||r.connectivity)}</td><td>${fmt(r.total_seconds)} s</td><td>${fmt(r.backend_peak_mb)} MB</td><td>${r.mode==='com_rag'?r.settings.top_k:'—'}</td><td><button data-view="${r.id}" aria-expanded="false">Visualizar</button> <button class="danger" data-del="${r.id}">Excluir</button></td></tr>`).join('')}</tbody></table></div>`:'<div class="empty">Nenhum experimento encontrado. Execute uma pergunta para registrar resultados reais.</div>';let selectedResult=0;
app.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>action(b,async()=>{
 const current=++selectedResult;
 const r=await api('/experiments/'+encodeURIComponent(b.dataset.view));
 if(current!==selectedResult||!b.isConnected)return;
 document.querySelector('[data-result-detail]')?.remove();
 app.querySelectorAll('[data-view]').forEach(button=>{button.setAttribute('aria-expanded','false');button.removeAttribute('aria-controls');});
 const row=b.closest('tr');
 const detailRow=document.createElement('tr');detailRow.setAttribute('data-result-detail','');
 const cell=document.createElement('td');cell.colSpan=row.cells.length;cell.className='result-detail-cell';detailRow.append(cell);
 cell.innerHTML=`<section class="card" id="result-detail" tabindex="-1" aria-label="Detalhes da execução"><div class="section-head"><h2>${esc(modes[r.mode])}</h2><button type="button" data-close-result>Fechar resposta</button></div>${resultCard(r)}<section data-inline-evaluation></section></section>`;
 row.insertAdjacentElement('afterend',detailRow);
 b.setAttribute('aria-expanded','true');b.setAttribute('aria-controls','result-detail');
 bindEvaluation();cell.querySelector('#result-detail').focus({preventScroll:true});row.scrollIntoView({behavior:'auto',block:'start'});
 cell.querySelector('[data-close-result]').onclick=()=>{detailRow.remove();b.setAttribute('aria-expanded','false');b.removeAttribute('aria-controls');b.focus({preventScroll:true});row.scrollIntoView({behavior:'auto',block:'nearest'});};
}));app.querySelectorAll('[data-del]').forEach(b=>b.onclick=()=>{if(confirm('Excluir esta execução e sua avaliação?'))action(b,async()=>{await api('/experiments/'+b.dataset.del,{method:'DELETE'});await results();});});}
['search','filter-mode','filter-model'].forEach(id=>document.getElementById(id).oninput=render);render();}
let resourceMonitorSession=null;
function resourceMonitorCard(){
 const rows=[['backend','API local'],['encoder','Embeddings (quando ativo)'],['ollama','Ollama (instâncias locais)'],['launcher','Iniciador (quando ativo)']];
 return `<section class="card" id="resource-monitor" aria-labelledby="resource-title"><div class="section-head"><h2 id="resource-title">Consumo atual do assistente</h2><small id="resource-updated" role="status">Aguardando medição…</small></div><div class="grid four">${[['ram','RAM dos processos (RSS)'],['cpu','CPU dos processos'],['system-cpu','CPU do computador'],['available','RAM disponível no computador']].map(([id,label])=>`<div><small>${label}</small><strong class="metric" id="resource-${id}">—</strong></div>`).join('')}</div><div class="table-wrap" style="margin-top:24px"><table><thead><tr><th>Componente</th><th>RAM atual (MiB)</th><th>CPU atual (%)</th></tr></thead><tbody>${rows.map(([id,label])=>`<tr id="resource-row-${id}"><td>${label}</td><td id="resource-${id}-ram">—</td><td id="resource-${id}-cpu">—</td></tr>`).join('')}</tbody></table></div><p id="resource-quality" class="muted"></p><p><small>Atualiza a cada 2 segundos enquanto esta seção estiver visível. CPU: percentual da capacidade total dos processadores lógicos, de 0 a 100%. RAM: soma de RSS, que pode contar memória compartilhada mais de uma vez. Não inclui o navegador nem memória de GPU. Ollama inclui todas as instâncias locais detectadas.</small></p><p><small>Este painel mostra o consumo atual. As métricas de cada experimento continuam registradas nos resultados.</small></p></section>`;
}
function stopResourceMonitor(){
 if(!resourceMonitorSession)return;
 resourceMonitorSession.active=false;
 clearTimeout(resourceMonitorSession.timer);
 resourceMonitorSession.controller?.abort();
 resourceMonitorSession=null;
}
function startResourceMonitor(){
 stopResourceMonitor();
 if(document.hidden||!administrator||location.hash!=='#parametros'||!document.querySelector('#resource-monitor'))return;
 const session={active:true,timer:null,controller:null};resourceMonitorSession=session;
 const set=(id,value)=>{const node=document.getElementById(id);if(node)node.textContent=value;};
 const value=(number,suffix='')=>number==null?'—':fmt(number,1)+suffix;
 async function update(){
  const controller=new AbortController();session.controller=controller;
  const deadline=setTimeout(()=>controller.abort(),8000);
  try{
   const response=await fetch('/api/resources',{signal:controller.signal,cache:'no-store'});
   if(response.status===401){stopResourceMonitor();await route();return;}
   if(!response.ok)throw Error('Falha na leitura');
   const data=await response.json();
   if(!session.active)return;
   set('resource-ram',value(data.process_rss_sum_mib,' MiB'));
   set('resource-cpu',value(data.process_cpu_percent,' %'));
   set('resource-system-cpu',value(data.system.cpu_percent,' %'));
   set('resource-available',value(data.system.ram_available_mib/1024,' GiB'));
   for(const [key,group] of Object.entries(data.groups)){
    set(`resource-${key}-ram`,value(group.rss_mib));set(`resource-${key}-cpu`,value(group.cpu_percent));
   }
   const messages=[];
   if(!data.complete)messages.push('Leitura parcial: alguns processos não puderam ser consultados.');
   if(!data.cpu_complete)messages.push('A CPU precisa de duas leituras consecutivas; novos processos entram na próxima atualização.');
   set('resource-quality',messages.join(' '));
   set('resource-updated',new Date(data.observed_at).toLocaleTimeString());
  }catch(error){
   if(session.active){
    for(const id of ['ram','cpu','system-cpu','available'])set('resource-'+id,'—');
    for(const group of ['backend','encoder','ollama','launcher'])for(const metric of ['ram','cpu'])set(`resource-${group}-${metric}`,'—');
    set('resource-updated','Não foi possível atualizar o consumo. Tentando novamente…');
   }
  }finally{
   clearTimeout(deadline);
   if(session.active)session.timer=setTimeout(update,2000);
  }
 }
 update();
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopResourceMonitor();else startResourceMonitor();});
window.addEventListener('pagehide',stopResourceMonitor);

async function config(){const c=await api('/config');const s=c.settings;const labels={model:'Modelo Ollama',embedding:'Modelo de embedding',chunk_size:'Chunk size (palavras)',overlap:'Sobreposição (palavras)',top_k:'Top-K',temperature:'Temperatura',max_tokens:'Máximo de tokens gerados',seed:'Seed',num_ctx:'Janela de contexto (tokens)',ollama_keep_alive_seconds:'Manter LLM na memória (segundos; 0 libera ao terminar)',num_thread:'Threads da LLM (0 = automático)',num_batch:'Lote de processamento do prompt',embedding_cache:'Cache local de embeddings'};app.innerHTML=heading('Ambiente e parâmetros','Configurações técnicas','Mantenha os parâmetros constantes entre condições. Mudanças no chunking exigem novo processamento da base.')+resourceMonitorCard()+`<div class="grid two"><section class="card"><h2>Parâmetros de execução</h2><p>Escolha um ponto de partida e confira os valores antes de salvar. Alterações de chunking exigem reprocessamento.</p><div class="actions"><button type="button" id="profile-memory">Priorizar pouca RAM</button><button type="button" id="profile-latency">Priorizar respostas consecutivas</button></div><p class="note">O cache reaproveita apenas vetores. A LLM sempre gera uma nova resposta. Desative o cache para medir recuperação sem reaproveitamento.</p><form id="config-form">${Object.entries(labels).map(([k,v])=>`<div class="field"><label for="cfg-${k}">${v}</label>${k==='embedding_cache'?`<select id="cfg-${k}" name="${k}"><option value="true" ${s[k]?'selected':''}>Ativado</option><option value="false" ${!s[k]?'selected':''}>Desativado</option></select>`:`<input id="cfg-${k}" name="${k}" value="${esc(s[k])}" ${typeof s[k]==='number'?`type="number" step="${k==='temperature'?'.1':'1'}"`:''} ${k==='embedding'?'readonly':''} required>`}</div>`).join('')}<button class="primary">Salvar configurações</button></form></section><section class="card"><h2>Modo de conectividade</h2><p>Condição declarada pelo pesquisador; não fazemos sondagens externas. O sinal do navegador indica uma rede, mas não comprova acesso à internet.</p><label for="connectivity">Condição atual</label><select id="connectivity">${Object.entries(connectivityLabels).map(([k,v])=>`<option value="${k}" ${connectivity===k?'selected':''}>${v}</option>`).join('')}</select><label style="margin-top:16px" for="connection-note">Como a condição foi verificada?</label><textarea id="connection-note" placeholder="Ex.: Wi-Fi desligado e cabo de rede desconectado.">${esc(connectivityNote)}</textarea><p><small>Sinal do navegador: ${navigator.onLine?'rede detectada':'offline'}. Nenhuma condição bloqueia o experimento.</small></p><h2>Computador do experimento</h2>${Object.entries(c.hardware).map(([k,v])=>`<div class="status"><strong>${esc(k.toUpperCase())}</strong><span>${esc(v)}</span></div>`).join('')}<div class="status">Ollama ${badge(c.ollama.connected,'Conectado','Desconectado')}</div><h3>Modelos instalados</h3><p>${c.ollama.models.map(m=>esc(m.name)).join('<br>')||'Nenhum modelo disponível.'}</p><div class="note">Endpoint fixo: 127.0.0.1:11434. Embeddings e fontes são processados localmente. O download inicial dos modelos é uma etapa separada.</div></section></div>`;const preset=values=>{const form=document.querySelector('#config-form');for(const [key,value] of Object.entries(values))form.elements[key].value=String(value);notice('Perfil preenchido. Confira os valores e salve para aplicar.');};
document.querySelector('#profile-memory').onclick=()=>preset({chunk_size:180,overlap:30,top_k:2,num_ctx:4096,max_tokens:256,num_batch:32,num_thread:2,ollama_keep_alive_seconds:0,embedding_cache:true});
document.querySelector('#profile-latency').onclick=()=>preset({chunk_size:180,overlap:30,top_k:2,num_ctx:4096,max_tokens:256,num_batch:128,num_thread:0,ollama_keep_alive_seconds:300,embedding_cache:true});
document.querySelector('#connectivity').onchange=e=>{connectivity=e.target.value;localStorage.setItem('connectivity',connectivity);updateConnectivity();};document.querySelector('#connection-note').oninput=e=>{connectivityNote=e.target.value;localStorage.setItem('connectivityNote',connectivityNote);};document.querySelector('#config-form').onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{const data=Object.fromEntries(new FormData(e.target));for(const k in s)if(typeof s[k]==='number')data[k]=Number(data[k]);data.embedding_cache=data.embedding_cache==='true';await api('/config',json(data,'PUT'));notice('Configurações salvas.');});};startResourceMonitor();}
const routes={administracao:administration,inicio:home,documentos:documents,experimento:experiment,perguntas:questions,resultados:results,configuracoes:userConfig,parametros:config};
async function route(){if(busy){notice('Aguarde a operação atual antes de navegar.');return;}stopResourceMonitor();const key=location.hash.slice(1)||'inicio';document.body.dataset.page=key;document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+key));try{await syncSession();if(['resultados','parametros','perguntas'].includes(key)&&!administrator){await administration();return;}await(routes[key]||home)();}catch(e){app.innerHTML=`<div class="card"><h1>Não foi possível carregar</h1><p>${esc(e.message)}</p><button onclick="location.reload()">Tentar novamente</button></div>`;}}
window.addEventListener('hashchange',route);
async function refreshAccess(){
 if(busy||document.hidden)return;
 const wasAdmin=administrator;
 try{await syncSession();if(wasAdmin!==administrator)await route();}catch(error){
  if(wasAdmin){administrator=false;comparison={};pair=null;app.innerHTML='<div class="card">Não foi possível verificar a sessão. Recarregue a página para continuar.</div>';updateAdminMenu();}
 }
}
window.addEventListener('focus',refreshAccess);
setInterval(refreshAccess,30000);
route();
