import csv, io, hashlib, uuid, threading, platform, sys
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
import psutil, httpx
from fastapi import FastAPI, UploadFile, File, HTTPException, Request, Depends, Query
from fastapi.responses import FileResponse, Response, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from .config import ROOT, DOCUMENTS, Settings
from . import storage, auth
from .rag import retriever
from .rag.embeddings import EmbeddingError
from .rag.loader import load_pages
from .llm import ollama
from .experiments.experiment import run
app=FastAPI(title="Assistente Acadêmico Local",docs_url=None,redoc_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1","testserver"])
lock=threading.Lock()
@contextmanager
def exclusive():
    if not lock.acquire(blocking=False): raise HTTPException(409,"Outra operação está em execução. Aguarde.")
    try: yield
    finally: lock.release()
def settings(): return Settings(**(storage.get("settings","current") or {}))
@app.middleware("http")
async def local_origin(request:Request,call_next):
    origin=request.headers.get("origin")
    if request.method not in ("GET","HEAD","OPTIONS") and origin and origin not in ("http://localhost:8000","http://127.0.0.1:8000"):
        return JSONResponse({"detail":"Origem não permitida"},status_code=403)
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Content-Security-Policy"]="default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
    return response
@app.exception_handler(EmbeddingError)
async def embedding_error(request,exc): return JSONResponse({"detail":str(exc)},status_code=503)
@app.exception_handler(ValueError)
async def value_error(request,exc): return JSONResponse({"detail":str(exc)},status_code=400)
@app.exception_handler(httpx.HTTPError)
async def network_error(request,exc): return JSONResponse({"detail":"Falha na comunicação local com Ollama. Verifique se ele está iniciado e se o modelo está instalado."},status_code=503)
class LoginInput(BaseModel):
    password: str = Field(min_length=1, max_length=1024)

@app.get("/api/auth/session")
def session(request: Request):
    return {"admin": auth.is_admin(request), "configured": bool(auth.credentials())}

@app.post("/api/auth/login")
def login(body: LoginInput, request: Request):
    token = auth.login(body.password, request)
    response = JSONResponse({"admin": True})
    response.set_cookie(auth.COOKIE, token, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https", max_age=auth.TTL, path="/api")
    return response

@app.post("/api/auth/logout")
def logout(request: Request):
    auth.logout(request)
    response=JSONResponse({"admin": False})
    response.delete_cookie(auth.COOKIE, path="/api")
    return response

@app.get("/api/history")
def history():
    return [auth.student_record(r) for r in storage.all_records("experiments")[::-1]]

@app.get('/api/history/page')
def history_page(offset:int=Query(default=0,ge=0),limit:int=Query(default=10,ge=1,le=50),
                 search:str=Query(default='',max_length=6000),mode:Literal['','com_rag','sem_rag']=''):
    return storage.history_page(offset,limit,search,mode)

@app.get('/api/history/{ident}')
def history_detail(ident:str,request:Request):
    record=storage.get('experiments',ident)
    if record is None:raise HTTPException(404,'Execução inexistente')
    if auth.is_admin(request):
        record['evaluation']=storage.get('evaluations',ident)
        return record
    return auth.student_record(record)

@app.get('/api/results/summary',dependencies=[Depends(auth.require_admin)])
def results_summary():return storage.results_summary()

@app.get('/api/experiments/{ident}',dependencies=[Depends(auth.require_admin)])
def experiment_detail(ident:str):
    record=storage.get('experiments',ident)
    if record is None:raise HTTPException(404,'Execução inexistente')
    record['evaluation']=storage.get('evaluations',ident)
    return record

@app.get("/api/status")
def status():
    s=settings();o=ollama.status()
    return {"ollama":o["connected"],"model":s.model,"model_available":any(m["name"]==s.model for m in o["models"]),
            "documents":len(storage.all_records("documents")),"index":retriever.info(s),"busy":lock.locked()}
@app.get("/api/config", dependencies=[Depends(auth.require_admin)])
def config():
    return {"settings":settings().model_dump(),"hardware":{"cpu":platform.processor() or platform.machine(),"cores":psutil.cpu_count(),
            "ram_gb":round(psutil.virtual_memory().total/1024**3,2),"os":platform.platform(),"python":sys.version.split()[0]},"ollama":ollama.status()}
@app.get("/api/resources", dependencies=[Depends(auth.require_admin)])
def resources():
    from .resources import monitor
    return monitor.snapshot()

@app.put("/api/config", dependencies=[Depends(auth.require_admin)])
def update_config(s:Settings):
    with exclusive(): storage.save("settings","current",s.model_dump())
    return s
@app.get("/api/documents")
def documents(): return storage.all_records("documents")
@app.post("/api/documents/upload")
def upload(file:UploadFile=File(...)):
    with exclusive():
        if len(documents())>=5: raise ValueError("Limite de 5 documentos")
        name=Path((file.filename or "documento.pdf").replace("\\","/")).name
        if not name.lower().endswith(".pdf"): raise ValueError("Selecione um arquivo PDF")
        ident=str(uuid.uuid4());path=DOCUMENTS/(ident+".pdf")
        size=0;digest=hashlib.sha256();prefix=b''
        try:
            with path.open('wb') as output:
                while chunk:=file.file.read(64*1024):
                    size+=len(chunk)
                    if size>20*1024*1024:raise ValueError("Limite de 20 MB por PDF")
                    if not prefix:
                        prefix=chunk[:5]
                        if prefix!=b'%PDF-':raise ValueError("Arquivo PDF inválido")
                    digest.update(chunk);output.write(chunk)
            if not size:raise ValueError("Arquivo PDF inválido")
            sha=digest.hexdigest()
            if any(d["sha256"]==sha for d in documents()):raise ValueError("Este PDF já foi adicionado")
            pages=load_pages(path)
        except Exception as exc:
            path.unlink(missing_ok=True)
            if isinstance(exc,ValueError):raise
            raise ValueError(f"Não foi possível ler o PDF: {exc}") from exc
        doc={"id":ident,"name":name,"pages":len(pages),"empty_pages":sum(not p["text"].strip() for p in pages),"bytes":size,"sha256":sha}
        storage.save("documents",ident,doc);return doc
@app.delete("/api/documents/{ident}")
def remove_document(ident:str):
    with exclusive():
        if not storage.get("documents",ident): raise HTTPException(404,"Documento não encontrado")
        (DOCUMENTS/(ident+".pdf")).unlink(missing_ok=True);storage.delete("documents",ident)
    return {"ok":True}
@app.post("/api/documents/process")
def process(force:bool=False):
    with exclusive(): return retriever.process(settings(),force=True) if force else retriever.process(settings())
class ExperimentInput(BaseModel):
    question:str=Field(min_length=5,max_length=6000)
    mode:Literal["com_rag","sem_rag"]
    pair_id:str|None=None
    question_id:str|None=None
    connectivity:Literal["preparation","limited","offline"]="offline"
    browser_online:bool|None=None
    connectivity_note:str=Field(default="",max_length=1000)
@app.post("/api/experiment")
def experiment(body:ExperimentInput,request:Request):
    with exclusive():
        record=run(body.question.strip(),body.mode,settings(),body.pair_id,body.question_id,body.connectivity,body.browser_online,body.connectivity_note)
        return record if auth.is_admin(request) else auth.student_record(record)
@app.post('/api/experiment/stream')
def experiment_stream(body:ExperimentInput,request:Request):
    from .experiments.streaming import events
    if lock.locked():raise HTTPException(409,'Outra operação está em execução. Aguarde.')
    def execute(on_token):
        with exclusive():
            return run(body.question.strip(),body.mode,settings(),body.pair_id,body.question_id,
                       body.connectivity,body.browser_online,body.connectivity_note,on_token=on_token)
    return StreamingResponse(events(execute,lambda record:record if auth.is_admin(request) else auth.student_record(record)),
                             media_type='application/x-ndjson',headers={'Cache-Control':'no-store','X-Accel-Buffering':'no'})

@app.get("/api/experiments", dependencies=[Depends(auth.require_admin)])
@app.get("/api/results", dependencies=[Depends(auth.require_admin)])
def experiments():
    return list(storage.iter_experiments())
@app.delete("/api/experiments/{ident}", dependencies=[Depends(auth.require_admin)])
def remove_experiment(ident:str):
    with exclusive():
        storage.delete("experiments",ident);storage.delete("evaluations",ident)
    return {"ok":True}
class Evaluation(BaseModel):
    experiment_id:str
    evaluator:str=Field(min_length=1,max_length=100)
    correctness:int=Field(ge=1,le=5)
    relevance:int=Field(ge=1,le=5)
    completeness:int=Field(ge=1,le=5)
    grounding:int=Field(ge=1,le=5)
    clarity:int=Field(ge=1,le=5)
    notes:str=Field(default="",max_length=6000)
@app.post("/api/evaluation", dependencies=[Depends(auth.require_admin)])
def evaluation(e:Evaluation):
    with exclusive():
        if not storage.get("experiments",e.experiment_id): raise HTTPException(404,"Experimento inexistente")
        storage.save("evaluations",e.experiment_id,e.model_dump())
    return {"ok":True}
class Question(BaseModel):
    question:str=Field(min_length=5,max_length=6000)
    category:Literal["Factual","Síntese","Interpretativa"]
    expected_answer:str=""
    reference_document:str=""
    reference_page:int|None=Field(default=None,ge=1)
    notes:str=""
@app.get("/api/questions", dependencies=[Depends(auth.require_admin)])
def questions(): return storage.all_records("questions")
@app.post("/api/questions", dependencies=[Depends(auth.require_admin)])
def add_question(q:Question):
    ident=str(uuid.uuid4());record={"id":ident,**q.model_dump()};storage.save("questions",ident,record);return record
@app.put("/api/questions/{ident}", dependencies=[Depends(auth.require_admin)])
def edit_question(ident:str,q:Question):
    if not storage.get("questions",ident): raise HTTPException(404,"Pergunta inexistente")
    record={"id":ident,**q.model_dump()};storage.save("questions",ident,record);return record
@app.delete("/api/questions/{ident}", dependencies=[Depends(auth.require_admin)])
def remove_question(ident:str): storage.delete("questions",ident);return {"ok":True}
@app.get("/api/results/export", dependencies=[Depends(auth.require_admin)])
def export():
    fields=["id","date","pair_id","connectivity","browser_online","connectivity_note","top_k","question","mode","model","model_digest","total_seconds","generation_seconds","llm_request_seconds","load_seconds","prompt_tokens","retrieval_seconds","ttft_seconds","tokens","tokens_per_second","backend_peak_mb","backend_with_encoder_peak_mb","encoder_memory_limited","encoder_revision","embedding_execution","runtime_revision","app_version","cpu_only","embedding_cache_hits","embedding_cache_misses","embedding_cache_enabled","embedding_cache_snapshot_known","embedding_cache_error","process_discovery_ms","ollama_peak_mb","documents","chunks","corpus_fingerprint","answer","settings","sources","evaluation"]
    import json
    def rows():
        stream=io.StringIO();writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader();yield "\ufeff"+stream.getvalue()
        for row in storage.iter_experiments():
            data={k:row.get(k) for k in fields}
            for k,v in data.items():
                if isinstance(v,(dict,list)):data[k]=json.dumps(v,ensure_ascii=False)
                elif isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")):data[k]="'"+v
            stream.seek(0);stream.truncate(0);writer.writerow(data);yield stream.getvalue()
    return StreamingResponse(rows(),media_type="text/csv; charset=utf-8",headers={"Content-Disposition":"attachment; filename=resultados.csv"})
from .seed import initialize
initialize()
app.mount("/static",StaticFiles(directory=ROOT/"frontend"),name="static")
@app.get("/")
def home(): return FileResponse(ROOT/"frontend/index.html")
