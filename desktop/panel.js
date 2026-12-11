'use strict';
const token = location.hash.slice(1) || sessionStorage.getItem('academic-launcher-token') || '';
if(token) sessionStorage.setItem('academic-launcher-token',token);
history.replaceState(null, '', '/');
const $ = id => document.getElementById(id);
const headers = {Authorization: `Bearer ${token}`, 'Content-Type': 'application/json'};
let timer, last;
async function action(path, body={}) {
  try {
    const response = await fetch(path, {method:'POST', headers, body:JSON.stringify(body)});
    if (!response.ok) {const result = await response.json(); throw Error(result.error || 'Outra operação está em andamento.');}
    await refresh();
  } catch(error) {$('error').textContent=error.message;}
}
async function refresh() {
  try {
    const response=await fetch('/status', {headers});
    if(!response.ok) throw Error('Abra o painel pelo atalho do aplicativo.');
    const s=await response.json(); last=s;
    $('message').textContent=s.message;
    $('error').textContent=s.error;
    $('hardware').textContent=`RAM disponível: ${s.ram_available_gib} GiB de ${s.ram_total_gib} GiB · Disco livre: ${s.disk_free_gib} GiB`;
    $('model').textContent=`Versão ${s.version} · Modelo inicial: ${s.model}. A viabilidade e a qualidade devem ser avaliadas neste computador.`;
    $('warning').textContent=s.other_ollama ? 'Há outro Ollama aberto. Feche-o para evitar consumo adicional de memória.' : '';
    $('logs-path').textContent=s.logs_directory;
    $('open').hidden=!(s.ready && s.admin_configured);
    $('admin').hidden=s.admin_configured || !s.ready;
    for(const id of ['start','prepare']) $(id).disabled=s.busy || s.ready;
    $('admin-form').querySelector('button').disabled=s.busy;
    clearTimeout(timer); timer=setTimeout(refresh,s.busy?1500:5000);
  } catch(error) {$('error').textContent=error.message;}
}
$('start').onclick=()=>action('/start');
$('prepare').onclick=()=>{
  if(confirm('Esta preparação utilizará internet para baixar os modelos. Continuar?')) action('/prepare');
};
$('admin-form').onsubmit=event=>{
  event.preventDefault();
  if($('password').value!==$('confirmation').value){$('error').textContent='As senhas precisam ser iguais.';return;}
  const password=$('password').value;
  $('password').value=''; $('confirmation').value='';
  action('/admin',{password});
};
$('diagnostic').onclick=async()=>{
  const response=await fetch('/diagnostic',{headers});
  $('log').textContent=response.ok ? await response.text() : 'Não foi possível ler os registros.';
};
$('shutdown').onclick=async()=>{
  if(!confirm('Encerrar o aplicativo? Aguarde a conclusão de qualquer experimento antes de continuar.'))return;
  clearTimeout(timer);
  const response=await fetch('/shutdown',{method:'POST',headers,body:'{}'});
  if(response.ok){$('message').textContent='Encerrando serviços locais… Pode fechar esta aba.'; document.querySelectorAll('button').forEach(b=>b.disabled=true);$('open').hidden=true;}
};
refresh();
