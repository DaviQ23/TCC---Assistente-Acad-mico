import time, uuid, platform, sys
from datetime import datetime, timezone
import psutil
from .. import storage
from ..rag import retriever
from ..llm.ollama import generate, status
from .metrics import MemorySampler

def run(question,mode,settings,pair_id=None,question_id=None,connectivity="offline",browser_online=None,connectivity_note=""):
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
        generated=generate(question,sources,settings)
    record={"id":str(uuid.uuid4()),"date":datetime.now(timezone.utc).isoformat(),"question":question,"question_id":question_id,
            "mode":mode,"model":settings.model,"model_digest":model.get("digest"),"pair_id":pair_id,
            "total_seconds":time.perf_counter()-start,"retrieval_seconds":retrieval_seconds,
            "settings":settings.model_dump(),"documents":len(storage.all_records("documents")),
            "chunks":retriever.info(settings)["chunks"],"index_ready":retriever.info(settings)["ready"],
            "top_k":settings.top_k if mode=="com_rag" else None,
            "connectivity":connectivity,"browser_online":browser_online,"connectivity_note":connectivity_note,
            "connectivity_method":"researcher_declaration_and_browser_signal_no_external_probe",
            "encoder_revision":retriever.ENCODER_REVISION,
            "embedding_execution":"isolated_process_per_call_cpu_1_thread",
            "corpus_fingerprint":retriever.fingerprint(settings),"sources":sources,
            "hardware":{"os":platform.platform(),"cpu":platform.processor(),"ram_mb":psutil.virtual_memory().total/1048576,"python":sys.version},
            **generated,**memory.result()}
    storage.save("experiments",record["id"],record)
    return record
