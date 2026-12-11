"""Retomada da compilação sem rede e remoção segura do alias temporário."""
import json
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager
import pytest
from desktop.windows import build


def test_short_alias_removed_after_success_and_error(tmp_path,monkeypatch):
    monkeypatch.setattr(build.sys,'platform','win32')
    monkeypatch.setattr(build,'occupied_drives',lambda:{'C:','R:'})
    calls=[]
    monkeypatch.setattr(build.subprocess,'run',lambda args,**kw:calls.append(args) or SimpleNamespace(returncode=0))
    with build.short_payload_path(tmp_path) as alias:
        assert alias=='S:'
    assert calls[0][1:]==['S:',str(tmp_path)]
    assert calls[1][1:]==['S:','/D']
    with pytest.raises(RuntimeError):
        with build.short_payload_path(tmp_path):raise RuntimeError('compile failed')
    assert calls[-1][1:]==['S:','/D']


def test_mapping_failure_never_deletes_other_drive(tmp_path,monkeypatch):
    monkeypatch.setattr(build.sys,'platform','win32')
    monkeypatch.setattr(build,'occupied_drives',lambda:{'C:'})
    calls=[]
    def failed(args,**kw):
        calls.append(args);raise build.subprocess.CalledProcessError(1,args)
    monkeypatch.setattr(build.subprocess,'run',failed)
    with pytest.raises(build.subprocess.CalledProcessError):
        with build.short_payload_path(tmp_path):pass
    assert len(calls)==1 and '/D' not in calls[0]


@pytest.fixture
def prepared(tmp_path):
    payload=tmp_path/'payload';compiler=tmp_path/'ISCC.exe';compiler.write_bytes(b'fixture')
    for name in ('runtime/python.exe','engine/ollama.exe','frontend/index.html','prerequisites/VC_redist.x64.exe'):
        p=payload/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'fixture')
    (payload/'desktop').mkdir()
    (payload/'desktop/app.json').write_text(json.dumps({'offline_bundle':True,'cpu_smoke_test_completed':True}))
    (payload/'integrity.json').write_text(json.dumps({'runtime/python.exe':build.sha256(payload/'runtime/python.exe')}))
    return payload,compiler,tmp_path/'output'


def test_compile_uses_alias_and_does_not_download(prepared,monkeypatch):
    payload,compiler,output=prepared
    @contextmanager
    def alias(p):
        assert p==payload
        yield 'R:'
    monkeypatch.setattr(build,'short_payload_path',alias)
    calls=[]
    monkeypatch.setattr(build,'run',lambda args,**kw:calls.append(args))
    monkeypatch.setattr(build,'download',lambda *a,**kw:pytest.fail('compile-only must never download'))
    build.compile_payload(payload,output,compiler,'offline')
    assert len(calls)==1
    assert '/DPayloadDir=R:' in calls[0]
    assert '/DBundleMode=offline' in calls[0]


def test_changed_payload_is_rejected_before_compiler(prepared,monkeypatch):
    payload,compiler,output=prepared
    (payload/'runtime/python.exe').write_bytes(b'changed')
    monkeypatch.setattr(build,'run',lambda *a,**kw:pytest.fail('cannot compile altered package'))
    with pytest.raises(RuntimeError,match='alterado'):
        build.compile_payload(payload,output,compiler,'offline')


def test_incomplete_validation_is_not_compiled(prepared,monkeypatch):
    payload,compiler,output=prepared
    (payload/'desktop/app.json').write_text(json.dumps({'offline_bundle':True}))
    with pytest.raises(RuntimeError,match='validacao CPU'):
        build.compile_payload(payload,output,compiler,'offline')
