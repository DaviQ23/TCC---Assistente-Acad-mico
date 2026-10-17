import os, threading, psutil
from ..rag.embeddings import active_worker_pids
class MemorySampler:
    """RSS amostrado; Ollama separado, soma pode contar páginas compartilhadas."""
    def __init__(self):
        self.stop=threading.Event();self.backend_peak=0;self.ollama_peak=None;self.ollama_scan_limited=False
        self.baseline=psutil.Process().memory_info().rss
        self.backend_tree_peak=self.baseline;self.encoder_memory_limited=False
    def sample(self):
        self.backend_peak=max(self.backend_peak,psutil.Process().memory_info().rss)
        tree_rss=psutil.Process().memory_info().rss
        for pid in active_worker_pids():
            try: tree_rss+=psutil.Process(pid).memory_info().rss
            except psutil.NoSuchProcess: pass
            except (OSError,psutil.AccessDenied): self.encoder_memory_limited=True
        self.backend_tree_peak=max(self.backend_tree_peak,tree_rss)
        rss=0;found=False
        try:
            for p in psutil.process_iter(["name","memory_info"]):
                try:
                    if "ollama" in (p.info["name"] or "").lower() and p.info["memory_info"]:
                        rss+=p.info["memory_info"].rss;found=True
                except (psutil.NoSuchProcess,psutil.AccessDenied): pass
        except (OSError,psutil.AccessDenied):
            self.ollama_scan_limited=True  # Sem permissão de enumerar processos: Ollama permanece indisponível.
        if found: self.ollama_peak=max(self.ollama_peak or 0,rss)
    def loop(self):
        while not self.stop.wait(.1): self.sample()
    def __enter__(self):
        self.sample();self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start();return self
    def __exit__(self,*args):
        self.stop.set();self.thread.join();self.sample()
    def result(self):
        return {"backend_peak_mb":self.backend_peak/1048576,"backend_baseline_mb":self.baseline/1048576,
                "backend_with_encoder_peak_mb":self.backend_tree_peak/1048576 if not self.encoder_memory_limited else None,
                "encoder_memory_limited":self.encoder_memory_limited,
                "ollama_peak_mb":self.ollama_peak/1048576 if self.ollama_peak is not None else None,"memory_sample_ms":100,"ollama_scan_limited":self.ollama_scan_limited}
