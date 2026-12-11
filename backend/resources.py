"""Consumo atual, sob demanda; não grava nem altera métricas dos experimentos."""
from datetime import datetime, timezone
import threading
import time
import psutil
from .rag.embeddings import active_worker_pids

MIB = 1024 ** 2


def system_times(value):
    fields = value._asdict()
    # guest/guest_nice já estão incluídos em user/nice no Linux.
    total = sum(fields.values()) - fields.get('guest', 0) - fields.get('guest_nice', 0)
    idle = fields.get('idle', 0) + fields.get('iowait', 0)
    return total, idle


class ResourceMonitor:
    def __init__(self):
        self.lock = threading.Lock()
        self.previous = {}
        self.previous_time = None
        self.previous_system = None
        self.cached = None

    def snapshot(self):
        with self.lock:
            now = time.monotonic()
            elapsed = now - self.previous_time if self.previous_time is not None else None
            if self.cached is not None and elapsed is not None and 0 <= elapsed < 1:
                return self.cached
            usable_delta = elapsed is not None and 0 < elapsed <= 10
            cores = psutil.cpu_count() or 1
            backend = psutil.Process()
            groups = {'backend': [backend], 'encoder': [], 'ollama': [], 'launcher': []}
            limited = {key: False for key in groups}
            for pid in active_worker_pids():
                try: groups['encoder'].append(psutil.Process(pid))
                except psutil.NoSuchProcess: pass
                except (OSError, psutil.AccessDenied): limited['encoder'] = True
            # O supervisor só entra se o pai for de fato o iniciador deste aplicativo.
            try:
                parent = backend.parent()
                if parent and 'desktop.launcher' in parent.cmdline():
                    groups['launcher'].append(parent)
            except (OSError, psutil.Error):
                limited['launcher'] = True
            try:
                for process in psutil.process_iter(['name']):
                    if process.info.get('name') is None:
                        limited['ollama'] = True
                    elif 'ollama' in process.info['name'].lower():
                        groups['ollama'].append(process)
            except (OSError, psutil.Error):
                limited['ollama'] = True
            observed = {}
            results = {}
            seen = set()
            for name, processes in groups.items():
                rss = 0
                cpu = 0.
                cpu_measured = 0
                read_count = 0
                for process in processes:
                    if process.pid in seen: continue
                    seen.add(process.pid)
                    try:
                        with process.oneshot():
                            key = (process.pid, process.create_time())
                            memory = process.memory_info().rss
                            times = process.cpu_times()
                        seconds = times.user + times.system
                        observed[key] = seconds
                        rss += memory
                        read_count += 1
                        if usable_delta and key in self.previous and seconds >= self.previous[key]:
                            cpu += (seconds - self.previous[key]) / elapsed / cores * 100
                            cpu_measured += 1
                    except psutil.NoSuchProcess: pass
                    except (OSError, psutil.AccessDenied): limited[name] = True
                empty = not read_count and not limited[name]
                complete = not limited[name]
                results[name] = {
                    'rss_mib': round(rss/MIB, 2) if read_count or empty else None,
                    'cpu_percent': round(min(100., max(0., cpu)), 2) if cpu_measured or empty else None,
                    'processes': read_count,
                    'complete': complete,
                    'cpu_complete': complete and cpu_measured == read_count,
                }
            ram = psutil.virtual_memory()
            current_system = system_times(psutil.cpu_times())
            system_cpu = None
            if usable_delta and self.previous_system is not None:
                total = current_system[0] - self.previous_system[0]
                idle = current_system[1] - self.previous_system[1]
                if total > 0 and idle >= 0:
                    system_cpu = round(min(100., max(0., (total-idle)/total*100)), 2)
            ram_values = [v['rss_mib'] for v in results.values() if v['rss_mib'] is not None]
            cpu_values = [v['cpu_percent'] for v in results.values() if v['cpu_percent'] is not None]
            cpu_ready = all(v['cpu_percent'] is not None for v in results.values())
            self.cached = {
                'observed_at': datetime.now(timezone.utc).isoformat(),
                'sample_window_seconds': round(elapsed, 3) if usable_delta else None,
                'cpu_logical_cores': cores,
                'groups': results,
                'process_rss_sum_mib': round(sum(ram_values), 2) if ram_values else None,
                'process_cpu_percent': round(min(100., sum(cpu_values)), 2) if cpu_ready else None,
                'complete': all(v['complete'] for v in results.values()),
                'cpu_complete': cpu_ready and all(v['cpu_complete'] for v in results.values()),
                'system': {'cpu_percent': system_cpu, 'ram_total_mib': round(ram.total/MIB, 2),
                           'ram_available_mib': round(ram.available/MIB, 2),
                           'ram_used_percent': ram.percent},
            }
            self.previous = observed
            self.previous_time = now
            self.previous_system = current_system
            return self.cached


monitor = ResourceMonitor()
