"""Services: financial calculations, policy state machine, scoring strategy, audit."""
import os, math, json, hashlib, secrets
from pathlib import Path
from dataclasses import dataclass
from typing import Protocol
from .models import AuditEvent, Notification, CreditApplication, CustomerProfile, LoanProduct, ScoringResult
from sqlalchemy import select
from fastapi import HTTPException
import jwt
from datetime import datetime, timedelta, timezone
import httpx
from joblib import load
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
ROLES=["client","officer","risk","underwriter","admin"]
SECRET=os.environ.get("JWT_SECRET") or secrets.token_hex(32)
def hash_password(p):
    salt=secrets.token_bytes(16)
    return salt.hex()+":"+hashlib.scrypt(p.encode(),salt=salt,n=16384,r=8,p=1).hex()
def check_password(p,h):
    try:
        s,v=h.split(":")
        return secrets.compare_digest(hashlib.scrypt(p.encode(),salt=bytes.fromhex(s),n=16384,r=8,p=1).hex(),v)
    except Exception: return False
def token(uid):
    return jwt.encode({"sub":str(uid),"exp":datetime.now(timezone.utc)+timedelta(hours=3)},SECRET,algorithm="HS256")
def decode(t):
    return int(jwt.decode(t,SECRET,algorithms=["HS256"])["sub"])
def financial(amount,months,rate,income,debt):
    if min(amount,months,income)<=0 or min(rate,debt)<0: raise ValueError("Некорректные значения")
    r=rate/1200
    p=amount/months if r==0 else amount*r/(1-(1+r)**(-months))
    balance=amount; schedule=[]
    for i in range(1,months+1):
        interest=balance*r; principal=min(balance,max(0,p-interest)); balance=max(0,balance-principal)
        schedule.append({"month":i,"payment":round(principal+interest,2),"principal":round(principal,2),"interest":round(interest,2),"balance":round(balance,2)})
    return {"payment":round(p,2),"overpayment":round(p*months-amount,2),"dti":(debt+p)/income,"loan_income":amount/income,"residual":round(income-debt-p,2),"schedule":schedule}
# event -> (allowed source states, role, destination)
TRANSITIONS={
 "submit":({"Draft","Requires Correction"},"client","Submitted"),
 "withdraw":({"Draft","Submitted","Under Verification","Requires Correction","Risk Review","Pending Approval"},"client","Withdrawn"),
 "verify":({"Submitted"},"officer","Under Verification"),
 "return":({"Under Verification"},"officer","Requires Correction"),
 "check":({"Under Verification"},"officer","Scoring in Progress"),
 "score":({"Scoring in Progress"},"risk","Risk Review"),
 "extra":({"Risk Review"},"risk","Under Verification"),
 "recommend":({"Risk Review"},"risk","Pending Approval"),
 "approve":({"Pending Approval"},"underwriter","Approved"),
 "reject":({"Pending Approval"},"underwriter","Rejected"),
}
class State:
    def __init__(self,name): self.name=name
    def next(self,event,role):
        allowed,actor,target=TRANSITIONS.get(event,(set(),None,None))
        if role!=actor: raise HTTPException(403,"Действие не разрешено для роли")
        if self.name not in allowed: raise HTTPException(409,"Недопустимый переход")
        return State(target)
def audit(db,user,action,app=None,previous="",new="",details=""):
    db.add(AuditEvent(user_id=user.id,application_id=app.id if app else None,action=action,previous=previous,new=new,details=details))
def transition(db,app,user,role,event,details=""):
    previous=app.status; app.status=State(previous).next(event,role).name
    audit(db,user,event,app,previous,app.status,details)
    if app.status in {"Approved","Rejected","Requires Correction","Withdrawn","Pending Approval"}:
        owner=db.get(CustomerProfile,app.customer_id)
        db.add(Notification(user_id=owner.user_id,application_id=app.id,text=f"Заявка №{app.id}: {app.status}"))
class BureauClient:
    def fetch(self,app):
        url=os.environ.get("BUREAU_URL","http://127.0.0.1:8001")
        try:
            with httpx.Client(timeout=3,trust_env=False) as client:
                response=client.post(url+"/report",json={"application_id":app.id,"features":app.features},headers={"Idempotency-Key":f"app-{app.id}"})
                response.raise_for_status(); return response.json()
        except (httpx.HTTPError,ValueError) as e: raise HTTPException(503,"Sandbox недоступен; статус не изменён") from e
class ScoringStrategy(Protocol):
    def predict(self,features:dict)->dict: ...
class TrainedModelStrategy:
    def predict(self,features):
        path=ROOT/"ml"/"model.joblib"
        if not path.exists(): raise HTTPException(503,"Модель не обучена: необходим разрешённый исследовательский датасет")
        bundle=load(path); cols=bundle["features"]
        if any(c not in features for c in cols): raise HTTPException(422,"Отсутствуют признаки модели")
        try: x=pd.DataFrame([{c:float(features[c]) for c in cols}])
        except Exception: raise HTTPException(422,"Признаки должны быть числовыми")
        p=float(bundle["model"].predict_proba(x)[0,1])
        cfg=json.loads((ROOT/"ml"/"policy.json").read_text())
        a,b=cfg["low_threshold"],cfg["high_threshold"]
        category="Low Risk" if p<a else ("Medium Risk" if p<b else "High Risk")
        baseline=bundle.get("baseline",{}); contributions={}
        for c in cols:
            z=x.copy(); z[c]=baseline.get(c,float(x[c].iloc[0]))
            contributions[c]=round(p-float(bundle["model"].predict_proba(z)[0,1]),5)
        factors=dict(sorted(contributions.items(),key=lambda item:abs(item[1]),reverse=True)[:5])
        return {"probability":p,"category":category,"score":round(300+550*(1-p)),"model_version":bundle["version"],"factors":factors,"route":"Стандартная проверка" if category=="Low Risk" else "Усиленная ручная проверка"}
class ApplicationRepository:
    def get(self,db,app_id):
        app=db.get(CreditApplication,app_id)
        if not app: raise HTTPException(404,"Заявка не найдена")
        return app
