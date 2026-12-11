"""Microbenchmarks locais em dados temporários; nunca escreve na coleta do usuário."""
import argparse
import inspect
import json
import os
import platform
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--component',choices=['embeddings','history','inference'],required=True)
parser.add_argument('--implementation',type=Path,default=Path(__file__).resolve().parents[1])
parser.add_argument('--corpus',type=Path,help='Pasta backend/data de origem; usada apenas para copiar documentos/índice/configurações, nunca a senha/coleta.')
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--records',type=int,default=1000)
args=parser.parse_args()
if not 1<=args.records<=10000:parser.error('--records precisa estar entre 1 e 10000')
if args.component=='inference' and args.corpus is None:parser.error('--corpus é necessário para inference')
if args.output.resolve().is_relative_to((args.implementation/'backend/data').resolve()):parser.error('Não escreva o relatório dentro dos dados da aplicação.')
sys.path.insert(0,str(args.implementation.resolve()))

with tempfile.TemporaryDirectory(prefix='academic-benchmark-') as directory:
    os.environ['ACADEMIC_DATA_DIR']=directory
    os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
    from backend import storage
    from backend.experiments.metrics import MemorySampler
    measurements=[]
    report={'kind':'technical_microbenchmark_not_scientific_collection','component':args.component,
            'python':platform.python_version(),'platform':platform.platform(),'network_condition':'not_verified',
            'measurements':measurements}

    def save(row):
        measurements.append(row)
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(row),flush=True)

    if args.component=='embeddings':
        from backend.rag import embeddings
        for iteration in range(3):
            start=time.perf_counter()
            with MemorySampler() as memory:
                vectors=embeddings.encode(['Qual é a função da membrana plasmática nas células humanas?'],
                                          'sentence-transformers/all-MiniLM-L6-v2')
            stats=embeddings.last_stats() if hasattr(embeddings,'last_stats') else {}
            save({'iteration':iteration+1,'seconds':time.perf_counter()-start,**memory.result(),**stats})
    elif args.component=='history':
        from backend.auth import student_record
        for n in range(args.records):
            ident=str(n)
            storage.save('experiments',ident,{'id':ident,'date':'2026-10-18T00:00:00Z','question':'Pergunta de teste '+ident,
                'answer':'Texto sintético de software, sem resultado acadêmico. '*200,'mode':'sem_rag','model':'test-only',
                'sources':[],'prompt':{'system':'contexto de teste '*500},'hardware':{},'settings':{}})
        start=time.perf_counter();cpu=time.process_time()
        with MemorySampler() as memory:
            result=storage.history_page(limit=10) if hasattr(storage,'history_page') else [student_record(r) for r in storage.all_records('experiments')[::-1]]
            payload=json.dumps(result,ensure_ascii=False).encode()
        save({'fixture_records':args.records,'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu,
              'payload_bytes':len(payload),**memory.result()})
    else:
        from backend.config import Settings,DOCUMENTS
        from backend.experiments.experiment import run
        from backend.rag import retriever
        source=args.corpus.resolve()
        with sqlite3.connect('file:'+str(source/'study.sqlite3')+'?mode=ro',uri=True) as c:
            for kind,ident,payload in c.execute("SELECT kind,id,payload FROM records WHERE kind IN ('documents','settings')"):
                storage.save(kind,ident,json.loads(payload))
        for name in ['index.faiss','index.json']:
            if (source/name).exists():shutil.copy2(source/name,Path(directory)/name)
        for p in (source/'documents').glob('*.pdf'):shutil.copy2(p,DOCUMENTS/p.name)
        settings=Settings(**(storage.get('settings','current') or {}));settings.max_tokens=64
        report['settings']=settings.model_dump()
        if not retriever.info(settings)['ready']:retriever.process(settings)
        for mode in ['sem_rag','sem_rag','com_rag','com_rag']:
            first=[];start=time.perf_counter()
            def on_token(text):
                if not first:first.append(time.perf_counter()-start)
            kwargs={'on_token':on_token} if 'on_token' in inspect.signature(run).parameters else {}
            record=run('Qual é a função da membrana plasmática nas células humanas?',mode,settings,
                       connectivity='limited',connectivity_note='Microbenchmark; internet não verificada.',**kwargs)
            report['model_digest']=record.get('model_digest')
            row={k:record.get(k) for k in ['mode','total_seconds','retrieval_seconds','generation_seconds','ttft_seconds',
                 'tokens','tokens_per_second','backend_peak_mb','backend_with_encoder_peak_mb','ollama_peak_mb',
                 'embedding_cache_hits','embedding_cache_misses','runtime_revision','load_seconds']}
            save({**row,'wall_seconds':time.perf_counter()-start,'first_callback_seconds':first[0] if first else None})
