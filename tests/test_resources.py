"""Medições do painel administrativo: deltas reais e controle de acesso."""
from collections import namedtuple
from contextlib import nullcontext
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from backend import resources, auth
from backend.main import app

Cpu = namedtuple('Cpu','user system idle iowait guest guest_nice')

class Process:
    def __init__(self,pid,rss,seconds,created=1):
        self.pid=pid;self.rss=rss;self.seconds=seconds;self.created=created
        self.info={'name':'ollama' if pid==3 else 'python'}
    def oneshot(self):return nullcontext()
    def create_time(self):return self.created
    def memory_info(self):return SimpleNamespace(rss=self.rss*1024**2)
    def cpu_times(self):return SimpleNamespace(user=self.seconds,system=0)
    def parent(self):return None

@pytest.fixture
def machine(monkeypatch):
    backend=Process(1,100,1)
    encoder=Process(2,20,.5)
    ollama=Process(3,200,4)
    state={'time':0.,'cpu':Cpu(10,5,85,0,0,0),'processes':[ollama],'workers':[2]}
    mapping={1:backend,2:encoder,3:ollama}
    monkeypatch.setattr(resources.time,'monotonic',lambda:state['time'])
    monkeypatch.setattr(resources.psutil,'cpu_count',lambda:4)
    monkeypatch.setattr(resources.psutil,'Process',lambda pid=None:mapping[pid or 1])
    monkeypatch.setattr(resources.psutil,'process_iter',lambda attrs:iter(state['processes']))
    monkeypatch.setattr(resources,'active_worker_pids',lambda:state['workers'])
    monkeypatch.setattr(resources.psutil,'cpu_times',lambda:state['cpu'])
    monkeypatch.setattr(resources.psutil,'virtual_memory',lambda:SimpleNamespace(total=4*1024**3,available=1024**3,percent=75.))
    return resources.ResourceMonitor(),state,backend,encoder,ollama


def test_initial_ram_and_cpu_requires_second_read(machine):
    monitor,state,*_=machine
    result=monitor.snapshot()
    assert result['process_rss_sum_mib']==320
    assert result['process_cpu_percent'] is None
    assert result['system']['cpu_percent'] is None
    assert result['system']['ram_available_mib']==1024
    assert result['complete'] is True


def test_cpu_normalized_to_machine_capacity(machine):
    monitor,state,backend,encoder,ollama=machine
    monitor.snapshot();state['time']=2
    backend.seconds=5;encoder.seconds=1.5;ollama.seconds=6
    state['cpu']=Cpu(12,6,86,0,0,0)
    result=monitor.snapshot()
    assert result['groups']['backend']['cpu_percent']==50
    assert result['groups']['encoder']['cpu_percent']==12.5
    assert result['groups']['ollama']['cpu_percent']==25
    assert result['process_cpu_percent']==87.5
    assert result['system']['cpu_percent']==75
    assert result['cpu_complete'] is True


def test_reads_cached_for_one_second(machine):
    monitor,state,backend,*_=machine
    first=monitor.snapshot();state['time']=.5;backend.rss=999
    assert monitor.snapshot() is first
    state['time']=2
    assert monitor.snapshot()['groups']['backend']['rss_mib']==999


def test_pid_reuse_and_pause_need_new_cpu_baseline(machine):
    monitor,state,backend,*_=machine
    monitor.snapshot();state['time']=2;backend.created=99;backend.seconds=100
    assert monitor.snapshot()['groups']['backend']['cpu_percent'] is None
    state['time']=100
    result=monitor.snapshot()
    assert result['groups']['backend']['cpu_percent'] is None
    assert result['system']['cpu_percent'] is None


def test_missing_ollama_is_zero_and_denied_scan_is_unavailable(machine,monkeypatch):
    monitor,state,*_=machine
    state['processes']=[]
    result=monitor.snapshot()
    assert result['groups']['ollama']['rss_mib']==0
    def denied(attrs):raise resources.psutil.AccessDenied(99)
    monkeypatch.setattr(resources.psutil,'process_iter',denied)
    state['time']=2
    result=monitor.snapshot()
    assert result['groups']['ollama']['rss_mib'] is None
    assert result['complete'] is False


def test_access_denied_does_not_erase_known_measurements(machine,monkeypatch):
    monitor,state,backend,encoder,ollama=machine
    def denied():raise resources.psutil.AccessDenied(ollama.pid)
    ollama.memory_info=denied
    result=monitor.snapshot()
    assert result['groups']['backend']['rss_mib']==100
    assert result['groups']['ollama']['rss_mib'] is None
    assert result['complete'] is False


def test_parent_launcher_is_included_only_when_identified(machine):
    monitor,state,backend,*_=machine
    parent=Process(4,10,.1);parent.cmdline=lambda:['python','-m','desktop.launcher']
    backend.parent=lambda:parent
    result=monitor.snapshot()
    assert result['groups']['launcher']['rss_mib']==10
    assert result['process_rss_sum_mib']==330


def test_system_guest_times_are_not_counted_twice():
    assert resources.system_times(Cpu(20,10,50,5,4,1))==(85,55)


def test_endpoint_requires_admin_before_sampling(monkeypatch):
    calls=[]
    monkeypatch.setattr(resources.monitor,'snapshot',lambda:calls.append(True) or {'observed_at':'sample'})
    student=TestClient(app)
    assert student.get('/api/resources').status_code==401
    assert calls==[]
    auth.configure('resource-test-admin-password')
    admin=TestClient(app)
    assert admin.post('/api/auth/login',json={'password':'resource-test-admin-password'}).status_code==200
    assert admin.get('/api/resources').json()=={'observed_at':'sample'}
    assert calls==[True]
    admin.post('/api/auth/logout')
    assert admin.get('/api/resources').status_code==401
