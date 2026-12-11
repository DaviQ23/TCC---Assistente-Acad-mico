import threading
import time
import psutil
from ..rag.embeddings import active_worker_pids

class MemorySampler:
    """RSS a cada 100 ms; descobre PIDs Ollama a cada segundo, sem ler RSS de todos os processos."""
    def __init__(self):
        self.stop=threading.Event()
        self.process=psutil.Process()
        self.baseline=self.process.memory_info().rss
        self.backend_peak=self.baseline;self.backend_tree_peak=self.baseline
        self.ollama_peak=None;self.ollama_scan_limited=False;self.encoder_memory_limited=False
        self.ollama_processes={};self.next_discovery=0

    def discover(self):
        processes={}
        try:
            for process in psutil.process_iter(['name']):
                try:
                    if 'ollama' in (process.info['name'] or '').lower():processes[process.pid]=process
                except psutil.NoSuchProcess:pass
                except psutil.AccessDenied:self.ollama_scan_limited=True
        except (OSError,psutil.AccessDenied):self.ollama_scan_limited=True
        self.ollama_processes=processes;self.next_discovery=time.monotonic()+1

    def sample(self,force_discovery=False):
        rss=self.process.memory_info().rss
        self.backend_peak=max(self.backend_peak,rss)
        tree_rss=rss
        for pid in active_worker_pids():
            try:tree_rss+=psutil.Process(pid).memory_info().rss
            except psutil.NoSuchProcess:pass
            except (OSError,psutil.AccessDenied):self.encoder_memory_limited=True
        self.backend_tree_peak=max(self.backend_tree_peak,tree_rss)
        if force_discovery or time.monotonic()>=self.next_discovery:self.discover()
        total=0;found=False
        for pid,process in list(self.ollama_processes.items()):
            try:total+=process.memory_info().rss;found=True
            except psutil.NoSuchProcess:self.ollama_processes.pop(pid,None)
            except (OSError,psutil.AccessDenied):self.ollama_scan_limited=True
        if found:self.ollama_peak=max(self.ollama_peak or 0,total)

    def loop(self):
        while not self.stop.wait(.1):self.sample()

    def __enter__(self):
        self.sample();self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start();return self

    def __exit__(self,*args):
        self.stop.set();self.thread.join();self.sample(force_discovery=True)

    def result(self):
        return {'backend_peak_mb':self.backend_peak/1048576,'backend_baseline_mb':self.baseline/1048576,
                'backend_with_encoder_peak_mb':self.backend_tree_peak/1048576 if not self.encoder_memory_limited else None,
                'encoder_memory_limited':self.encoder_memory_limited,
                'ollama_peak_mb':self.ollama_peak/1048576 if self.ollama_peak is not None else None,
                'memory_sample_ms':100,'process_discovery_ms':1000,'ollama_scan_limited':self.ollama_scan_limited}
