import os, time, subprocess, sys, pathlib, tempfile
os.environ['DATABASE_URL']='sqlite:///'+str(pathlib.Path(tempfile.mkdtemp())/'test.db')
os.environ['JWT_SECRET']='test-only-not-a-production-secret'
os.environ['BUREAU_URL']='http://127.0.0.1:18001'
from fastapi.testclient import TestClient
from backend.main import app
from backend.services import financial,State,check_password,hash_password
from fastapi import HTTPException
import pytest
import httpx
@pytest.fixture(scope='module')
def clients():
    p=subprocess.Popen([sys.executable,'-m','uvicorn','backend.bureau:app','--host','127.0.0.1','--port','18001'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                if httpx.get('http://127.0.0.1:18001/health',timeout=.2,trust_env=False).status_code==200:break
            except Exception: time.sleep(.1)
        with TestClient(app) as c:
            yield c
    finally:p.terminate();p.wait(timeout=10)
def auth(c,role):
    r=c.post('/api/login',json={'email':role+'@demo.local','password':'Demo12345!'})
    assert r.status_code==200,r.text
    return {'Authorization':'Bearer '+r.json()['token']}
def create(c,h):
    r=c.post('/api/applications',headers=h,json={'product_id':1,'amount':120000,'months':12,'income':100000,'debt':5000,'features':{}})
    assert r.status_code==201,r.text
    return r.json()['id']
def action(c,h,id,event,comment=''):
    return c.post(f'/api/applications/{id}/action',headers=h,json={'event':event,'comment':comment})
def test_financial_zero_rate():
    f=financial(120000,12,0,100000,5000)
    assert f['payment']==10000 and f['overpayment']==0 and f['dti']==.15 and f['schedule'][-1]['balance']==0
def test_financial_interest():
    f=financial(1000000,12,12,300000,15000)
    assert 88848<f['payment']<88850
    assert abs(sum(v['principal'] for v in f['schedule'])-1000000)<.1
def test_invalid_financial():
    with pytest.raises(ValueError):financial(100,0,12,100,0)
def test_hash():
    p=hash_password('abc12345!'); assert check_password('abc12345!',p) and not check_password('bad',p)
def test_terminal():
    with pytest.raises(HTTPException) as e:State('Approved').next('submit','client')
    assert e.value.status_code==409
def test_unauthorized(clients): assert clients.get('/api/applications').status_code==401
def test_rbac(clients):
    h=auth(clients,'client');assert clients.get('/api/users',headers=h).status_code==403
def test_register_isolation(clients):
    h=auth(clients,'client');a=create(clients,h)
    r=clients.post('/api/register',json={'email':'other@demo.local','password':'DemoOther123!','name':'Other'})
    assert r.status_code==201
    hh={'Authorization':'Bearer '+r.json()['token']}
    assert clients.get(f'/api/applications/{a}',headers=hh).status_code==404
def test_correction(clients):
    c=clients;h=auth(c,'client');o=auth(c,'officer');a=create(c,h)
    assert action(c,h,a,'submit').status_code==200
    assert action(c,o,a,'verify').status_code==200
    assert action(c,o,a,'check').status_code==422
    assert action(c,o,a,'return','Нет документа').json()['status']=='Requires Correction'
    assert action(c,h,a,'submit').json()['status']=='Submitted'
def test_real_http_sandbox(clients):
    c=clients;h=auth(c,'client'); o=auth(c,'officer');a=create(c,h)
    assert c.post(f'/api/applications/{a}/documents',headers=h,files={'file':('demo.txt',b'demo','text/plain')}).status_code==200
    assert action(c,h,a,'submit').status_code==200; assert action(c,o,a,'verify').status_code==200
    r=action(c,o,a,'check'); assert r.status_code==200,r.text
    assert r.json()['bureau']['report']['sandbox'] is True
    assert r.json()['status']=='Scoring in Progress'
def test_workflow_mock_strategy(clients,monkeypatch):
    # A test double of the scoring interface, NOT research data, NOT evidence of model accuracy.
    from backend import main
    monkeypatch.setattr(main.TrainedModelStrategy,'predict',lambda self,features:dict(probability=.2,category='Medium Risk',score=740,model_version='TEST-DOUBLE',factors={},route='manual test'))
    c=clients;h=auth(c,'client');o=auth(c,'officer');risk=auth(c,'risk');uw=auth(c,'underwriter');a=create(c,h)
    assert c.post(f'/api/applications/{a}/documents',headers=h,files={'file':('demo.txt',b'only test','text/plain')}).status_code==200
    for actor,event,comment,expected in [(h,'submit','','Submitted'),(o,'verify','','Under Verification'),(o,'check','','Scoring in Progress'),(risk,'score','','Risk Review'),(risk,'recommend','Тестовое заключение','Pending Approval'),(uw,'approve','Тест решения','Approved')]:
        r=action(c,actor,a,event,comment);assert r.status_code==200,r.text;assert r.json()['status']==expected
    assert action(c,uw,a,'reject','Нельзя').status_code==409
    n=c.get('/api/notifications',headers=h).json();assert any('Approved' in k['text'] and k['application_id']==a for k in n)
def test_reject_wrong_role(clients):
    c=clients;h=auth(c,'client');a=create(c,h)
    assert action(c,h,a,'approve','fake').status_code==403
def test_upload_limit(clients):
    c=clients;h=auth(c,'client');a=create(c,h)
    r=c.post(f'/api/applications/{a}/documents',headers=h,files={'file':('x.txt',b'x'*2000001,'text/plain')})
    assert r.status_code==413
def test_no_model_fail_closed(clients):
    c=clients;h=auth(c,'client');o=auth(c,'officer');risk=auth(c,'risk');a=create(c,h)
    c.post(f'/api/applications/{a}/documents',headers=h,files={'file':('demo.txt',b'only test','text/plain')})
    action(c,h,a,'submit');action(c,o,a,'verify');action(c,o,a,'check')
    r=action(c,risk,a,'score')
    assert r.status_code==503
    assert c.get(f'/api/applications/{a}',headers=risk).json()['status']=='Scoring in Progress'
