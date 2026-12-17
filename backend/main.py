"""CreditFlow API. All requests scoped by authenticated role. Educational only."""
import os, hashlib, json
from pathlib import Path
from datetime import datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from .models import *
from .services import *
ROOT=Path(__file__).resolve().parents[1]
def seed():
    with Session.begin() as db:
        for role in ROLES:
            if not db.scalar(select(Role).where(Role.name==role)): db.add(Role(name=role))
        db.flush()
        if not db.scalar(select(LoanProduct)): db.add(LoanProduct(name="Потребительский кредит (демо)",annual_rate=20,max_amount=10000000,max_months=60))
        if os.getenv("DEMO_SEED","1")=="1":
            for role in ROLES:
                email=f"{role}@demo.local"
                if not db.scalar(select(User).where(User.email==email)):
                    u=User(email=email,name={"client":"Клиент Demo","officer":"Кредитный специалист","risk":"Риск-аналитик","underwriter":"Андеррайтер","admin":"Администратор"}[role],role_id=db.scalar(select(Role).where(Role.name==role)).id,password_hash=hash_password("Demo12345!"))
                    db.add(u); db.flush()
                    if role=="client": db.add(CustomerProfile(user_id=u.id))
@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine); seed()
    yield
app=FastAPI(title="CreditFlow",description="Учебный прототип, не банковская система",version="1.0",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],allow_methods=["*"],allow_headers=["*"])
bearer=HTTPBearer(auto_error=False)
def get_db():
    with Session() as db:
        yield db
def auth(creds:HTTPAuthorizationCredentials=Depends(bearer),db=Depends(get_db)):
    try: uid=decode(creds.credentials); user=db.get(User,uid)
    except Exception: raise HTTPException(401,"Необходима авторизация")
    if not user or not user.active: raise HTTPException(401,"Пользователь недоступен")
    return user,db.get(Role,user.role_id).name
def require(role,*roles):
    if role not in roles: raise HTTPException(403,"Нет доступа")
def obj(x):
    return {c.name:getattr(x,c.name) for c in x.__table__.columns if c.name!="password_hash"}
def one(db,model,application_id):
    return db.scalar(select(model).where(model.application_id==application_id).order_by(model.id.desc()))
def get_app(db,app_id,user,role):
    a=ApplicationRepository().get(db,app_id)
    if role=="client" and db.get(CustomerProfile,a.customer_id).user_id!=user.id: raise HTTPException(404,"Заявка не найдена")
    return a
def serialize(db,a,detail=False):
    d=obj(a); ir=one(db,IncomeRecord,a.id); debt=one(db,DebtObligation,a.id); u=db.get(User,db.get(CustomerProfile,a.customer_id).user_id)
    d.update(client=u.name,income=ir.monthly if ir else 0,debt=debt.monthly_payment if debt else 0)
    d["finance"]=financial(a.amount,a.months,a.annual_rate,d["income"],d["debt"])
    if not detail: d["finance"].pop("schedule")
    score=one(db,ScoringResult,a.id); d["scoring"]=obj(score) if score else None
    if detail:
        for key,model in [("documents",ApplicantDocument),("history",AuditEvent),("reviews",ReviewTask)]:
            d[key]=[obj(v) for v in db.scalars(select(model).where(model.application_id==a.id).order_by(model.id))]
        for key,model in [("decision",CreditDecision),("bureau",CreditBureauReport)]:
            rec=one(db,model,a.id); d[key]=obj(rec) if rec else None
    return d
class Credentials(BaseModel):
    email:str=Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",max_length=254)
    password:str=Field(min_length=8,max_length=128)
class Register(Credentials): name:str=Field(min_length=2,max_length=100)
class ApplicationInput(BaseModel):
    product_id:int=1
    amount:float=Field(gt=0,le=100000000)
    months:int=Field(gt=0,le=120)
    income:float=Field(gt=0,le=1000000000)
    debt:float=Field(ge=0,le=1000000000)
    features:dict[str,float]=Field(default_factory=dict)
class Action(BaseModel):
    event:str
    comment:str=Field(default="",max_length=2000)
class ProductInput(BaseModel):
    name:str=Field(min_length=2,max_length=100)
    annual_rate:float=Field(ge=0,le=100)
    max_amount:float=Field(gt=0)
    max_months:int=Field(gt=0,le=120)
class PolicyInput(BaseModel):
    low_threshold:float=Field(gt=0,lt=1)
    high_threshold:float=Field(gt=0,lt=1)
class UserPatch(BaseModel):
    active:bool
    role:str
@app.get("/api/health")
def health(): return {"status":"ok","model_ready":(ROOT/"ml/model.joblib").exists(),"demo":True}
@app.post("/api/register",status_code=201)
def register(data:Register,db=Depends(get_db)):
    if db.scalar(select(User).where(User.email==data.email.lower())): raise HTTPException(409,"Email уже зарегистрирован")
    u=User(name=data.name,email=data.email.lower(),password_hash=hash_password(data.password),role_id=db.scalar(select(Role).where(Role.name=="client")).id)
    db.add(u); db.flush(); db.add(CustomerProfile(user_id=u.id)); audit(db,u,"register"); db.commit()
    return {"token":token(u.id),"user":obj(u)|{"role":"client"}}
@app.post("/api/login")
def login(data:Credentials,db=Depends(get_db)):
    u=db.scalar(select(User).where(User.email==data.email.lower()))
    if not u or not u.active or not check_password(data.password,u.password_hash): raise HTTPException(401,"Неверные учётные данные")
    audit(db,u,"login"); db.commit()
    return {"token":token(u.id),"user":obj(u)|{"role":db.get(Role,u.role_id).name}}
@app.get("/api/me")
def me(ctx=Depends(auth)): return obj(ctx[0])|{"role":ctx[1]}
@app.get("/api/products")
def products(ctx=Depends(auth),db=Depends(get_db)): return [obj(p) for p in db.scalars(select(LoanProduct))]
@app.post("/api/products")
def product_create(data:ProductInput,ctx=Depends(auth),db=Depends(get_db)):
    u,r=ctx; require(r,"admin"); p=LoanProduct(**data.model_dump()); db.add(p); audit(db,u,"create_product"); db.commit(); return obj(p)
@app.get("/api/users")
def users(ctx=Depends(auth),db=Depends(get_db)):
    require(ctx[1],"admin"); return [obj(u)|{"role":db.get(Role,u.role_id).name} for u in db.scalars(select(User))]
@app.patch("/api/users/{uid}")
def user_update(uid:int,data:UserPatch,ctx=Depends(auth),db=Depends(get_db)):
    u,r=ctx; require(r,"admin"); target=db.get(User,uid)
    if not target: raise HTTPException(404,"Пользователь не найден")
    if target.id==u.id or data.role not in ROLES: raise HTTPException(422,"Недопустимое изменение")
    if data.role=="client" and not db.scalar(select(CustomerProfile).where(CustomerProfile.user_id==uid)): db.add(CustomerProfile(user_id=uid))
    target.active=data.active; target.role_id=db.scalar(select(Role).where(Role.name==data.role)).id
    audit(db,u,"edit_user",details=f"User {uid}, role {data.role}, active={data.active}"); db.commit(); return {"ok":True}
@app.get("/api/audit")
def audit_log(ctx=Depends(auth),db=Depends(get_db)):
    require(ctx[1],"admin"); return [obj(v) for v in db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(500))]
@app.get("/api/policy")
def policy(ctx=Depends(auth)):
    require(ctx[1],"admin"); p=ROOT/"ml/policy.json"
    return json.loads(p.read_text()) if p.exists() else {"low_threshold":0.15,"high_threshold":0.35}
@app.put("/api/policy")
def update_policy(data:PolicyInput,ctx=Depends(auth),db=Depends(get_db)):
    u,r=ctx; require(r,"admin")
    if data.low_threshold>=data.high_threshold: raise HTTPException(422,"Нижний порог должен быть меньше верхнего")
    (ROOT/"ml/policy.json").write_text(json.dumps(data.model_dump(),indent=2))
    audit(db,u,"update_demo_route",details=str(data.model_dump())); db.commit(); return data
@app.get("/api/applications")
def applications(ctx=Depends(auth),db=Depends(get_db)):
    u,r=ctx; q=select(CreditApplication).order_by(CreditApplication.id.desc())
    if r=="client":
        p=db.scalar(select(CustomerProfile).where(CustomerProfile.user_id==u.id)); q=q.where(CreditApplication.customer_id==p.id)
    return [serialize(db,a) for a in db.scalars(q)]
def validate_product(db,data):
    p=db.get(LoanProduct,data.product_id)
    if not p or data.amount>p.max_amount or data.months>p.max_months: raise HTTPException(422,"Параметры не соответствуют продукту")
    if len(data.features)>100 or any(not math.isfinite(v) for v in data.features.values()): raise HTTPException(422,"Некорректные признаки")
    return p
@app.post("/api/applications",status_code=201)
def create_application(data:ApplicationInput,ctx=Depends(auth),db=Depends(get_db)):
    u,r=ctx; require(r,"client"); p=validate_product(db,data)
    profile=db.scalar(select(CustomerProfile).where(CustomerProfile.user_id==u.id))
    a=CreditApplication(customer_id=profile.id,product_id=p.id,amount=data.amount,months=data.months,annual_rate=p.annual_rate,features=data.features)
    db.add(a); db.flush(); db.add_all([IncomeRecord(application_id=a.id,monthly=data.income),DebtObligation(application_id=a.id,monthly_payment=data.debt)])
    audit(db,u,"create",a,"","Draft"); db.commit(); return serialize(db,a,True)
@app.put("/api/applications/{aid}")
def update_application(aid:int,data:ApplicationInput,ctx=Depends(auth),db=Depends(get_db)):
    u,r=ctx; require(r,"client"); a=get_app(db,aid,u,r)
    if a.status not in ("Draft","Requires Correction"): raise HTTPException(409,"Редактирование недоступно")
    p=validate_product(db,data); a.product_id=p.id;a.amount=data.amount;a.months=data.months;a.annual_rate=p.annual_rate;a.features=data.features
    one(db,IncomeRecord,aid).monthly=data.income;one(db,DebtObligation,aid).monthly_payment=data.debt
    old_report=one(db,CreditBureauReport,aid)
    if old_report: db.delete(old_report)
    audit(db,u,"edit",a,a.status,a.status); db.commit(); return serialize(db,a,True)
@app.get("/api/applications/{aid}")
def detail(aid:int,ctx=Depends(auth),db=Depends(get_db)):
    return serialize(db,get_app(db,aid,*ctx),True)
@app.post("/api/applications/{aid}/documents")
async def upload(aid:int,file:UploadFile=File(...),ctx=Depends(auth),db=Depends(get_db)):
    u,r=ctx; require(r,"client"); a=get_app(db,aid,u,r)
    if a.status not in ("Draft","Requires Correction"): raise HTTPException(409,"Документы можно добавить только в черновике или на доработке")
    if file.content_type not in ("application/pdf","image/png","image/jpeg","text/plain"): raise HTTPException(415,"PDF, PNG, JPEG, TXT")
    content=await file.read(2_000_001)
    if not content or len(content)>2_000_000: raise HTTPException(413,"Размер 1 байт–2 МБ")
    # Demo metadata only, never retain real identity document contents.
    d=ApplicantDocument(application_id=aid,filename=Path(file.filename or "doc").name[:200],mime=file.content_type,size=len(content),sha256=hashlib.sha256(content).hexdigest())
    db.add(d); audit(db,u,"attach_demo_document",a); db.commit(); return obj(d)
@app.post("/api/applications/{aid}/action")
def action(aid:int,data:Action,ctx=Depends(auth),db=Depends(get_db)):
    u,r=ctx; a=get_app(db,aid,u,r); e=data.event
    State(a.status).next(e,r) # reject before side effects
    if e=="check":
        docs=list(db.scalars(select(ApplicantDocument).where(ApplicantDocument.application_id==aid)))
        if not docs: raise HTTPException(422,"Требуется демонстрационный документ")
        rep=BureauClient().fetch(a)
        prior=one(db,CreditBureauReport,aid)
        if prior: prior.report=rep
        else: db.add(CreditBureauReport(application_id=aid,external_id=rep["external_id"],report=rep))
        for d in docs: d.verified=True
    elif e=="score":
        if not one(db,CreditBureauReport,aid): raise HTTPException(409,"Нет ответа бюро")
        result=TrainedModelStrategy().predict(a.features); db.add(ScoringResult(application_id=aid,**result))
    elif e in ("recommend","extra"):
        if not data.comment.strip(): raise HTTPException(422,"Требуется заключение")
        if not one(db,ScoringResult,aid): raise HTTPException(409,"Нет результата скоринга")
        db.add(ReviewTask(application_id=aid,reviewer_id=u.id,conclusion=data.comment,result=e))
    elif e in ("approve","reject"):
        if not data.comment.strip(): raise HTTPException(422,"Требуется основание решения")
        if not one(db,ReviewTask,aid): raise HTTPException(409,"Нет заключения")
        db.add(CreditDecision(application_id=aid,officer_id=u.id,approved=e=="approve",reason=data.comment))
    elif e=="return" and not data.comment.strip(): raise HTTPException(422,"Укажите причину возврата")
    transition(db,a,u,r,e,data.comment); db.commit(); return serialize(db,a,True)
@app.get("/api/notifications")
def notifications(ctx=Depends(auth),db=Depends(get_db)):
    return [obj(n) for n in db.scalars(select(Notification).where(Notification.user_id==ctx[0].id).order_by(Notification.id.desc()))]
@app.post("/api/notifications/{nid}/read")
def read_notification(nid:int,ctx=Depends(auth),db=Depends(get_db)):
    n=db.get(Notification,nid)
    if not n or n.user_id!=ctx[0].id: raise HTTPException(404,"Не найдено")
    n.read=True; db.commit(); return {"ok":True}
@app.get("/api/research")
def research(ctx=Depends(auth)):
    require(ctx[1],"risk","underwriter","admin")
    f=ROOT/"ml/results.json"; return json.loads(f.read_text()) if f.exists() else {"ready":False,"message":"Исследовательский датасет ожидает согласования"}
@app.get("/api/scoring-schema")
def schema(ctx=Depends(auth)):
    f=ROOT/"ml/features.json"; return json.loads(f.read_text()) if f.exists() else []
if (ROOT/"frontend/dist").exists(): app.mount("/",StaticFiles(directory=ROOT/"frontend/dist",html=True),name="web")
