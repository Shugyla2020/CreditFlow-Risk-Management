"""Independent HTTP sandbox. Not a commercial credit bureau."""
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
import hashlib
app=FastAPI(title="Credit Bureau Sandbox",version="1.0")
class Request(BaseModel):
    application_id:int
    features:dict={}
@app.get("/health")
def health(): return {"status":"ok","sandbox":True}
@app.post("/report")
def report(data:Request,idempotency_key:str=Header(...)):
    if idempotency_key!=f"app-{data.application_id}": raise HTTPException(400,"Invalid idempotency key")
    return {"external_id":hashlib.sha256(idempotency_key.encode()).hexdigest()[:24],"sandbox":True,"source":"demo applicant supplied characteristics","features":data.features,"status":"received"}
