import time, uuid, platform, sys, os
from datetime import datetime, timezone
import psutil
from .. import storage
from ..rag import retriever
from ..llm.ollama import generate, status
from .metrics import MemorySampler
from ..rag.embeddings import last_stats

RUNTIME_REVISION="limited-hardware-v1"

def run(question,mode,settings,pair_id=None,question_id=None,connectivity="offline",browser_online=None,connectivity_note="",on_token=None):
    available=status()
    model=next((m for m in available["models"] if m["name"]==settings.model),None)
    if model is None: raise ValueError("Modelo indisponível no Ollama. Verifique Configurações.")
    if model.get("remote_host") or model.get("remote_model") or "cloud" in settings.model.lower():
        raise ValueError("Modelos remotos/cloud não são permitidos. Instale um modelo local.")
    start=time.perf_counter()
    with MemorySampler() as memory:
        retrieval_start=time.perf_counter()
        sources=retriever.retrieve(question,settings) if mode=="com_rag" else []
        retrieval_seconds=time.perf_counter()-retrieval_start if sources else 0
        generated=generate(question,sources,settings,on_token=on_token) if on_token is not None else generate(question,sources,settings)
    total_seconds=time.perf_counter()-start
    index_info=retriever.info(settings)
    cache_stats=last_stats() if mode=='com_rag' else {'embedding_cache_hits':0,'embedding_cache_misses':0}
    record={"id":str(uuid.uuid4()),"date":datetime.now(timezone.utc).isoformat(),"question":question,"question_id":question_id,
            "mode":mode,"model":settings.model,"model_digest":model.get("digest"),"pair_id":pair_id,
            "total_seconds":total_seconds,"retrieval_seconds":retrieval_seconds,
            "settings":settings.model_dump(),"documents":len(storage.all_records("documents")),
            "chunks":index_info["chunks"],"index_ready":index_info["ready"],
            "top_k":settings.top_k if mode=="com_rag" else None,
            "connectivity":connectivity,"browser_online":browser_online,"connectivity_note":connectivity_note,
            "connectivity_method":"researcher_declaration_and_browser_signal_no_external_probe",
            "runtime_revision":RUNTIME_REVISION,
            "app_version":os.environ.get("ACADEMIC_APP_VERSION"),
            "cpu_only":os.environ.get("ACADEMIC_CPU_ONLY") == "1",
            **cache_stats,
            "encoder_revision":retriever.ENCODER_REVISION,
            "embedding_execution":"isolated_process_per_call_cpu_1_thread",
            "corpus_fingerprint":retriever.fingerprint(settings),"sources":sources,
            "hardware":{"os":platform.platform(),"cpu":platform.processor(),"ram_mb":psutil.virtual_memory().total/1048576,"python":sys.version},
            **generated,**memory.result()}
    storage.save("experiments",record["id"],record)
    return record
