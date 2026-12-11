// Executa as funções reais do painel com DOM/rede controlados, sem inferência.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../../frontend/js/app.js'),'utf8');
const code=source.slice(source.indexOf('let resourceMonitorSession='),source.indexOf('async function config()'));
const nodes=new Map();
const node=id=>{if(!nodes.has(id))nodes.set(id,{textContent:''});return nodes.get(id);};
const handlers={},timers=new Map();let next=0,requests=0,signal;
const group={rss_mib:20,cpu_percent:5};
const context={administrator:true,location:{hash:'#parametros'},AbortController,
 document:{hidden:false,querySelector:()=>node('panel'),getElementById:node,addEventListener:(event,fn)=>handlers[event]=fn},
 window:{addEventListener:(event,fn)=>handlers[event]=fn},
 fmt:value=>String(value),Date,Error,
 setTimeout:(fn,ms)=>{const id=++next;timers.set(id,{fn,ms});return id;},clearTimeout:id=>timers.delete(id),
 fetch:async(url,options)=>{requests++;signal=options.signal;return {ok:true,status:200,json:async()=>({observed_at:new Date().toISOString(),process_rss_sum_mib:80,process_cpu_percent:20,complete:true,cpu_complete:true,system:{cpu_percent:25,ram_available_mib:1024},groups:{backend:group,encoder:group,ollama:group,launcher:group}})};},
 route:async()=>{},
};
vm.createContext(context);vm.runInContext(code,context);
(async()=>{
 assert.match(context.resourceMonitorCard(),/Consumo atual do assistente/);
 context.startResourceMonitor();await new Promise(setImmediate);
 assert.equal(requests,1);assert.equal(node('resource-ram').textContent,'80 MiB');
 assert.equal(node('resource-available').textContent,'1 GiB');
 assert.equal([...timers.values()].filter(t=>t.ms===2000).length,1);
 context.document.hidden=true;handlers.visibilitychange();
 assert.equal(timers.size,0);assert.equal(signal.aborted,true);
 context.document.hidden=false;handlers.visibilitychange();await new Promise(setImmediate);
 assert.equal(requests,2);
 context.stopResourceMonitor();assert.equal(timers.size,0);
 context.location.hash='#inicio';context.startResourceMonitor();await new Promise(setImmediate);
 assert.equal(requests,2);
 context.location.hash='#parametros';context.administrator=false;context.startResourceMonitor();
 assert.equal(requests,2);
 console.log('Painel: atualização, pausa, retomada, navegação e acesso administrativo verificados.');
})().catch(error=>{console.error(error);process.exitCode=1;});
