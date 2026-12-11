"""Testes do instalador/supervisor; não são experimentos de qualidade da IA."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch
import zipfile

from desktop.paths import environment, ROOT
from desktop.launcher import ControlServer, handler_for, stop_process
from desktop.windows.build import extract, copy_source, require_windows


class DesktopTests(unittest.TestCase):
    def test_paths_isolate_study_and_cpu(self):
        env = environment(Path('/app'), Path('/data'))
        self.assertEqual(env['ACADEMIC_DATA_DIR'], '/data/study')
        self.assertEqual(env['ACADEMIC_CPU_ONLY'], '1')
        self.assertEqual(env['OLLAMA_NUM_PARALLEL'], '1')
        self.assertEqual(env['ACADEMIC_OLLAMA_URL'], 'http://127.0.0.1:11435')
        self.assertEqual(env['HF_HUB_OFFLINE'], '1')

    def test_no_build_for_other_platform(self):
        with patch('sys.platform', 'darwin'), self.assertRaises(RuntimeError):
            require_windows()

    def test_zip_rejects_traversal_and_drives(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ('../private.txt', 'C:/private.txt', '..\\private.txt', '/private.txt'):
                archive = root / 'bad.zip'
                with zipfile.ZipFile(archive, 'w') as z: z.writestr(name, 'private')
                with self.assertRaises(ValueError): extract(archive, root / 'output')
            self.assertFalse((root / 'private.txt').exists())

    def test_copy_source_excludes_real_data(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            copy_source(target)
            self.assertTrue((target/'backend/main.py').exists())
            self.assertFalse((target/'backend/data').exists())
            self.assertFalse((target/'backups').exists())
            self.assertFalse(list(target.rglob('*.sqlite3')))
            self.assertFalse(list(target.rglob('*.pdf')))

    def test_new_profile_and_existing_settings_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            env=environment(ROOT, Path(temp))
            cmd=[sys.executable,'-m','desktop.bootstrap','initialize','--model','llama3.2:1b']
            subprocess.run(cmd, cwd=ROOT, env=env, check=True)
            db=Path(env['ACADEMIC_DATA_DIR'])/'study.sqlite3'
            with sqlite3.connect(db) as connection:
                first=json.loads(connection.execute("SELECT payload FROM records WHERE kind='settings'").fetchone()[0])
                self.assertEqual(first['model'],'llama3.2:1b')
                self.assertEqual(first['ollama_keep_alive_seconds'],0)
                first['model']='modelo-preservado'
                connection.execute("UPDATE records SET payload=? WHERE kind='settings'",(json.dumps(first),))
            subprocess.run(cmd,cwd=ROOT,env=env,check=True)
            with sqlite3.connect(db) as connection:
                saved=json.loads(connection.execute("SELECT payload FROM records WHERE kind='settings'").fetchone()[0])
            self.assertEqual(saved,first)

    def test_admin_password_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            env=environment(ROOT,Path(temp))
            base=[sys.executable,'-m','desktop.bootstrap']
            subprocess.run(base+['initialize'],cwd=ROOT,env=env,check=True)
            subprocess.run(base+['admin'],input=b'{"password":"senha-experimental-123"}',cwd=ROOT,env=env,check=True)
            db=Path(env['ACADEMIC_DATA_DIR'])/'study.sqlite3'
            with sqlite3.connect(db) as c:
                before=c.execute("SELECT payload FROM records WHERE kind='auth'").fetchone()[0]
            again=subprocess.run(base+['admin'],input=b'{"password":"outra-senha-123456"}',cwd=ROOT,env=env,capture_output=True)
            self.assertNotEqual(again.returncode,0)
            with sqlite3.connect(db) as c:
                after=c.execute("SELECT payload FROM records WHERE kind='auth'").fetchone()[0]
            self.assertEqual(before,after)
            self.assertNotIn('senha-experimental',before)

    def test_url_must_be_loopback(self):
        with tempfile.TemporaryDirectory() as temp:
            env=environment(ROOT,Path(temp))
            env['ACADEMIC_OLLAMA_URL']='http://example.com:11434'
            result=subprocess.run([sys.executable,'-c','import backend.config'],env=env,cwd=ROOT,capture_output=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn(b'127.0.0.1',result.stderr)

    def test_stop_only_owned_child(self):
        child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(120)'])
        foreign=subprocess.Popen([sys.executable,'-c','import time; time.sleep(120)'])
        try:
            stop_process(child)
            self.assertIsNotNone(child.poll())
            self.assertIsNone(foreign.poll())
            stop_process(child)  # Processo já encerrado: não usa PID reciclado.
        finally:
            foreign.terminate();foreign.wait()


class FakeController:
    root=ROOT
    def __init__(self):self.actions=[]
    def status(self):return {'ready':True}
    def diagnostic(self):return 'somente registros locais'
    def launch_job(self,action):self.actions.append(action);return True
    def prepare(self):pass
    def start(self):pass
    def set_admin(self,password):pass


class PanelSecurityTests(unittest.TestCase):
    def setUp(self):
        self.controller=FakeController()
        self.server=ControlServer(('127.0.0.1',0),handler_for(self.controller,'secret-token','test-id'))
        self.url=f'http://127.0.0.1:{self.server.server_port}'
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join()
    def request(self,path,method='GET',token=None,origin=None,body=None):
        headers={}
        if token:headers['Authorization']='Bearer '+token
        if origin:headers['Origin']=origin
        data=json.dumps(body or {}).encode() if method=='POST' else None
        return urlopen(Request(self.url+path,data=data,headers=headers,method=method),timeout=3)
    def test_no_token_denies_data_and_mutations(self):
        for path,method in [('/status','GET'),('/prepare','POST'),('/diagnostic','GET')]:
            with self.assertRaises(HTTPError) as exc:self.request(path,method,origin=self.url)
            self.assertEqual(exc.exception.code,403)
        self.assertFalse(self.controller.actions)
    def test_foreign_origin_denies_even_with_token(self):
        with self.assertRaises(HTTPError) as exc:self.request('/prepare','POST','secret-token','https://example.com')
        self.assertEqual(exc.exception.code,403)
    def test_authorized_action_and_static_csp(self):
        with self.request('/start','POST','secret-token',self.url) as response:self.assertEqual(response.status,202)
        self.assertEqual(len(self.controller.actions),1)
        with self.request('/') as response:
            self.assertIn("script-src 'self'",response.headers['Content-Security-Policy'])
            self.assertNotIn(b'secret-token',response.read())
    def test_invalid_json_structure(self):
        data=b'[]'
        request=Request(self.url+'/start',data=data,headers={'Authorization':'Bearer secret-token','Origin':self.url},method='POST')
        with self.assertRaises(HTTPError) as exc:urlopen(request,timeout=3)
        self.assertEqual(exc.exception.code,400)


if __name__=='__main__':unittest.main()
