import os,tempfile,sys
os.environ['ACADEMIC_DATA_DIR']=tempfile.mkdtemp(prefix='admin-tests-')
sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from backend.main import app
from backend import auth,storage
import backend.main as main
record={'id':'test','date':'2026-10-14','question':'Pergunta de teste','mode':'com_rag','model':'test','answer':'Resposta de teste','total_seconds':123,'backend_peak_mb':99,'settings':{},'hardware':{'private':True},'sources':[{'document':'artigo.pdf','page':1,'text':'Texto','similarity':.9}],'prompt':'private'}
storage.save('experiments','test',record)
student=TestClient(app);admin=TestClient(app)
for path in ['/api/results','/api/experiments','/api/results/export','/api/config','/api/questions']:
 assert student.get(path).status_code==401,path
assert student.put('/api/config',json={}).status_code==401
before_questions=storage.all_records('questions')
for method,path in [('post','/api/questions'),('put','/api/questions/nonexistent'),('delete','/api/questions/nonexistent')]:
 assert getattr(student,method)(path,**({'json':{}} if method!='delete' else {})).status_code==401
assert storage.all_records('questions')==before_questions
assert student.delete('/api/experiments/test').status_code==401
assert student.post('/api/evaluation',json={}).status_code==401
assert student.get('/api/auth/session').json()=={'admin':False,'configured':False}
assert student.post('/api/auth/login',json={'password':'anything'}).status_code==503
public=student.get('/api/history').json()[0]
assert set(public)=={'id','date','question','mode','model','answer','sources'}
assert set(public['sources'][0])=={'document','page','text'}
main.run=lambda *args:record
assert 'total_seconds' not in student.post('/api/experiment',json={'question':'Pergunta de teste','mode':'com_rag'}).json()
auth.configure('senha-de-teste-apenas-123')
assert student.post('/api/auth/login',json={'password':'wrong'}).status_code==401
response=admin.post('/api/auth/login',json={'password':'senha-de-teste-apenas-123'})
assert response.status_code==200
assert 'HttpOnly' in response.headers['set-cookie'] and 'SameSite=strict' in response.headers['set-cookie']
assert admin.get('/api/results').json()[0]['total_seconds']==123
assert admin.get('/api/results/export').status_code==200
assert admin.get('/api/questions').status_code==200
question={'question':'Pergunta administrativa de teste?','category':'Factual','expected_answer':'Referência privada de teste'}
created=admin.post('/api/questions',json=question)
assert created.status_code==200
question_id=created.json()['id']
assert admin.put('/api/questions/'+question_id,json={**question,'question':'Pergunta administrativa editada?'}).status_code==200
assert student.delete('/api/questions/'+question_id).status_code==401
assert storage.get('questions',question_id)['question']=='Pergunta administrativa editada?'
assert admin.delete('/api/questions/'+question_id).status_code==200
assert storage.get('questions',question_id) is None
assert storage.all_records('questions')==before_questions
main.ollama.status=lambda: {'connected':False,'models':[]}
configuration=admin.get('/api/config')
assert configuration.status_code==200
assert admin.put('/api/config',json=configuration.json()['settings']).status_code==200
assert admin.post('/api/experiment',json={'question':'Pergunta de teste','mode':'com_rag'}).json()['total_seconds']==123
assert admin.post('/api/auth/logout',headers={'origin':'https://evil.example'}).status_code==403
old=admin.cookies.get(auth.COOKIE)
assert admin.post('/api/auth/logout').status_code==200
admin.cookies.set(auth.COOKIE,old,path='/api')
assert admin.get('/api/results').status_code==401
assert admin.get('/api/questions').status_code==401
assert admin.post('/api/auth/login',json={'password':'senha-de-teste-apenas-123'}).status_code==200
auth.configure('outra-senha-de-teste-123')
assert admin.get('/api/results').status_code==401
assert admin.get('/api/questions').status_code==401
for _ in range(5):assert student.post('/api/auth/login',json={'password':'bad'}).status_code==401
assert student.post('/api/auth/login',json={'password':'bad'}).status_code==429
assert storage.get('experiments','test')==record
print('PASS: public redaction, protected routes, login, logout, replay rejection, password rotation, origin check, rate limit, preserved records.')
