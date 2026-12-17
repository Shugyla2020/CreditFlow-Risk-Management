from pathlib import Path
import subprocess, html
P=Path(__file__).parent
HEADER='digraph G { graph [bgcolor="white", pad="0.25", ranksep="0.65", nodesep="0.35", fontname="Arial", fontsize=16, labelloc=t]; node [shape=box, style="rounded,filled", fillcolor="#EAF4F4", color="#356579", fontname="Arial", fontsize=11, margin="0.12"]; edge [color="#537C8E", fontname="Arial", fontsize=9, arrowsize=.7];'
def make(name,title,body):
    s=HEADER+'label="'+title+'";\n'+body+'\n}'
    fn=P/(name+'.dot');fn.write_text(s)
    for fmt in ['png','svg']:
        subprocess.run(['dot','-T'+fmt,str(fn),'-o',str(P/(name+'.'+fmt))],check=True)
actors={"client":"Клиент","officer":"Кредитный специалист","risk":"Риск-аналитик","underwriter":"Андеррайтер","admin":"Администратор"}
ucs=[("UC01","Регистрация","client"),("UC02","Авторизация","client"),("UC03","Создание черновика","client"),("UC04","Редактирование","client"),("UC05","Документ","client"),("UC06","Отправка","client"),("UC07","Статус / уведомления","client"),("UC08","Отзыв","client"),("UC09","Принять на проверку","officer"),("UC10","Возврат","officer"),("UC11","Проверить и запросить бюро","officer"),("UC12","Скоринг","risk"),("UC13","Заключение","risk"),("UC14","Дополнительная проверка","risk"),("UC15","Решение","underwriter"),("UC16","Пользователи","admin"),("UC17","Продукты / пороги","admin"),("UC18","Аудит","admin"),("UC19","ML-аналитика","risk")]
body='rankdir=LR; node [shape=ellipse];\n'
for k,v in actors.items(): body+=f'{k} [shape=box,fillcolor="#D3E4EF",label="{v}"];\n'
body+='subgraph cluster_system {label="CreditFlow";color="#A9C1CB";'
for k,v,a in ucs: body+=f'{k} [label="{k} {v}"];\n'
body+='auth [label="Проверка токена / RBAC"]; bureau [label="HTTP-запрос Sandbox"]; notify [label="Создать уведомление"]; }\n'
for k,v,a in ucs: body+=f'{a} -> {k} [arrowhead=none];\n'
body+='UC03 -> auth [style=dashed,label="«include»"]; UC11 -> bureau [style=dashed,label="«include»"]; UC15 -> notify [style=dashed,label="«include»"]; UC10 -> UC11 [style=dashed,label="«extend»"]; UC14 -> UC13 [style=dashed,label="«extend»"]; UC08 -> UC07 [style=dashed,label="«extend»"];'
make('01_use_case','Use Case | варианты использования',body)
from sys import path
path.insert(0,str(P.parent))
from backend.services import TRANSITIONS
states=sorted({s for sources,_,dest in TRANSITIONS.values() for s in sources|{dest}})
body='rankdir=LR; start [shape=point]; start -> Draft;'
for s in states:
    label=s.replace(' ','\\n')
    sty=',peripheries=2,fillcolor="#DCEDE2"' if s in ('Approved','Rejected','Withdrawn') else ''
    body+=f'"{s}" [label="{label}"{sty}];\n'
for e,(sources,role,dest) in TRANSITIONS.items():
    for source in sources: body+=f'"{source}" -> "{dest}" [label="{e} [{role}]"];\n'
make('02_state','State Machine | жизненный цикл заявки',body)
make('03_activity','Activity | процесс и исключения','''
rankdir=TB;
subgraph cluster_client {label="Клиент"; color="#C0D5DD"; start [shape=point]; form [label="Заполнить черновик"]; submit [label="Отправить"]; correction [label="Исправить"]; end [shape=doublecircle,label="Получить статус"];}
subgraph cluster_officer {label="Кредитный специалист"; color="#C0D5DD"; verify [label="Принять на проверку"]; docs [shape=diamond,label="Документы полны?"]; back [label="Возврат на доработку"]; retry [label="Повторить позже"];}
subgraph cluster_external {label="Внешняя система"; color="#C0D5DD"; ext [label="HTTP Sandbox"]; response [shape=diamond,label="Ответ получен?"];}
subgraph cluster_system {label="Система скоринга"; color="#C0D5DD"; fork [shape=rect,height=.07,width=2,label="",fillcolor="#356579"]; finance [label="Аннуитет / DTI"]; model [label="Модель ML"]; join [shape=rect,height=.07,width=2,label="",fillcolor="#356579"];}
subgraph cluster_risk {label="Риск-аналитик"; color="#C0D5DD"; assess [label="Анализ прогноза"]; more [shape=diamond,label="Доп. проверка?"]; report [label="Заключение"];}
subgraph cluster_underwriter {label="Андеррайтер"; color="#C0D5DD"; decision [shape=diamond,label="Решение"]; approved [label="Одобрено"]; rejected [label="Отклонено"];}
start->form->submit->verify->docs; docs->back [label="Нет"];back->correction->submit;docs->ext [label="Да"]; ext->response;response->retry [label="Нет / timeout"];retry->ext;response->fork [label="Да"];fork->finance;fork->model; finance->join;model->join;join->assess->more;more->verify [label="Да"];more->report [label="Нет"];report->decision;decision->approved [label="Да"];decision->rejected [label="Нет"];approved->end;rejected->end;
''')
entities={
'User':'id / email / password_hash / name / role_id / active',
'Role':'id / name',
'CustomerProfile':'id / user_id / phone',
'CreditApplication':'id / customer_id / product_id / amount / months / annual_rate / status / features',
'LoanProduct':'id / name / annual_rate / max_amount / max_months',
'IncomeRecord':'id / application_id / monthly',
'DebtObligation':'id / application_id / monthly_payment',
'ApplicantDocument':'id / application_id / filename / mime / sha256 / size / verified',
'CreditBureauReport':'id / application_id / external_id / report',
'ScoringResult':'id / application_id / probability / category / score / model_version / factors / route',
'ReviewTask':'id / application_id / reviewer_id / conclusion / result',
'CreditDecision':'id / application_id / officer_id / approved / reason',
'AuditEvent':'id / application_id / user_id / action / previous / new / details',
'Notification':'id / user_id / application_id / text / read',
}
rels=[('Role','User','1 : N'),('User','CustomerProfile','1 : 0..1'),('CustomerProfile','CreditApplication','1 : N'),('LoanProduct','CreditApplication','1 : N'),('CreditApplication','IncomeRecord','1 : 1'),('CreditApplication','DebtObligation','1 : 1'),('CreditApplication','ApplicantDocument','1 : N'),('CreditApplication','CreditBureauReport','1 : 0..1'),('CreditApplication','ScoringResult','1 : N'),('CreditApplication','ReviewTask','1 : N'),('CreditApplication','CreditDecision','1 : 0..1'),('CreditApplication','AuditEvent','0..1 : N'),('CreditApplication','Notification','1 : N'),('User','ReviewTask','1 : N'),('User','CreditDecision','1 : N'),('User','AuditEvent','1 : N'),('User','Notification','1 : N')]
body='rankdir=LR; node [shape=record];\n'
for k,v in entities.items():body+=f'{k} [label="«entity»\\n{k}|{v.replace(" / ","\\l")}\\l"];\n'
for a,b,r in rels:body+=f'{a}->{b} [label="{r}",arrowhead=none];\n'
make('04_entities','Analysis model | 14 entity-классов',body)
make('05_analysis','Analysis model | Boundary / Control / Entity','''
rankdir=LR;
subgraph cluster_b {label="«boundary»"; client [label="Client UI"]; officer [label="Verification UI"]; risk [label="Risk UI"]; underwriter [label="Approval UI"]; admin [label="Admin UI"];}
subgraph cluster_c {label="«control»"; auth [label="Auth Controller"]; application [label="Application Service"]; verification [label="Verification Service"]; scoring [label="Scoring Service"]; decisions [label="Decision Service"]; administration [label="Admin Service"];}
subgraph cluster_e {label="«entity»"; user [label="User, Role, CustomerProfile"]; app [label="CreditApplication, LoanProduct"]; fin [label="IncomeRecord, DebtObligation"]; doc [label="ApplicantDocument, CreditBureauReport"]; score [label="ScoringResult, ReviewTask"]; dec [label="CreditDecision, Notification"]; audit [label="AuditEvent"];}
client->auth;client->application;officer->verification;risk->scoring;underwriter->decisions;admin->administration;auth->user;application->app;application->fin;verification->doc;verification->app;scoring->score;scoring->app;decisions->dec;decisions->app;administration->user;administration->audit;application->audit;decisions->audit;
''')
make('06_design','Design Class | слои и паттерны','''
rankdir=LR; node [shape=record];
API [label="FastAPI controllers|+ get_app(db, id, user, role): CreditApplication\\l+ action(id, data): dict\\l+ auth(token): tuple\\l"];
Repo [label="ApplicationRepository|+ get(db, id: int): CreditApplication\\l"];
State [label="State|+ name: str\\l+ next(event: str, role: str): State\\l"];
App [label="CreditApplication|+ id: int\\l+ status: str\\l+ features: JSON\\l+ amount: float\\l"];
Strategy [label="«interface» ScoringStrategy|+ predict(features: dict): dict\\l"];
ML [label="TrainedModelStrategy|+ predict(features: dict): dict\\l"];
Bureau [label="BureauClient|+ fetch(app: CreditApplication): dict\\l"];
Audit [label="AuditEvent|+ user_id: int\\l+ previous: str\\l+ new: str\\l"];
Doc [label="ApplicantDocument|+ filename: str\\l+ verified: bool\\l"];
Result [label="ScoringResult|+ probability: float\\l+ category: str\\l+ score: int\\l"];
Role [label="Role|+ name: str\\l"];
User [label="User|+ role_id: int\\l+ name: str\\l+ active: bool\\l"];
API->Repo [style=dashed,label="uses"];Repo->App [label="loads"];API->State [style=dashed,label="transition"];State->App [label="status"];API->Strategy [style=dashed];ML->Strategy [arrowhead=empty,style=dashed,label="realizes"];API->Bureau [style=dashed];App->Doc [dir=both,arrowtail=diamond,label="1 : 0..*"];App->Result [dir=both,arrowtail=diamond,label="1 : 0..*"];App->Audit [label="1 : 0..*"];Role->User [dir=both,arrowtail=odiamond,label="1 : 0..*"];
''')
make('07_er','ER | реляционная модель','rankdir=LR; node [shape=record];\n'+'\n'.join(f'{k} [label="{k}|PK id\\l'+v.replace('id / ','',1).replace(' / ','\\l')+'\\l"];' for k,v in entities.items())+'\n'+'\n'.join(f'{a}->{b} [label="{r}",arrowhead=none];' for a,b,r in rels))
make('08_components','Component | модули и интерфейсы','''
rankdir=LR;
browser [label="React + TypeScript\\nPlotly UI"];api [label="FastAPI REST\\nJWT / RBAC"];service [label="Service layer\\nState / Financial / Audit"];repo [label="Repository\\nSQLAlchemy"];db [shape=cylinder,label="PostgreSQL"];ml [label="ScoringStrategy\\njoblib model"];bureau [label="Credit Bureau Sandbox\\nFastAPI / HTTP"];notify [label="Notification service\\nDB + UI"];browser->api [label="HTTPS JSON"];api->service;service->repo;repo->db [label="SQL"];service->ml [label="predict"];service->bureau [label="POST /report"];service->notify;notify->db;
''')
make('09_deployment','Deployment | Docker Compose','''
rankdir=LR;
subgraph cluster_user {label="Устройство пользователя"; browser [label="Web Browser"];}
subgraph cluster_host {label="Docker host"; ui [label="frontend build\\nStatic assets"];api [label="backend:8000\\nFastAPI"];db [shape=cylinder,label="db:5432\\nPostgreSQL volume"];ml [label="model.joblib\\nread locally"];bureau [label="bureau:8001\\nSandbox"];ui->api [label="REST"];api->db [label="TCP"];api->ml [label="read"];api->bureau [label="HTTP"]; }
browser->api [label="HTTP local demo"];api->ui [label="static"];
''')
sequences=[
("register",["Клиент","React","API","DB"],[(0,1,"email/password"),(1,2,"POST /register"),(2,3,"INSERT user/profile"),(3,2,"id"),(2,1,"JWT + user"),(1,2,"POST /login"),(2,3,"SELECT user"),(2,1,"JWT")]),
("submit",["Клиент","React","API","DB"],[(0,1,"Анкета"),(1,2,"POST /applications"),(2,3,"INSERT app/income/debt/audit"),(2,1,"Draft"),(1,2,"POST /action submit"),(2,3,"UPDATE + audit"),(2,1,"Submitted")]),
("score",["Риск-аналитик","React","API","Strategy","DB"],[(0,1,"Запуск"),(1,2,"POST /action score"),(2,4,"SELECT app/report"),(2,3,"predict(features)"),(3,2,"probability, factors"),(2,4,"INSERT scoring + audit"),(2,1,"Risk Review")]),
("approval",["Андеррайтер","React","API","State","DB"],[(0,1,"Решение + причина"),(1,2,"POST /action approve/reject"),(2,3,"next(event,role)"),(3,2,"Approved/Rejected"),(2,4,"INSERT decision, notification, audit"),(2,1,"final status")]),
("notify",["Клиент","React","API","DB"],[(0,1,"Уведомления"),(1,2,"GET /notifications"),(2,3,"SELECT by user_id"),(3,2,"notifications"),(2,1,"JSON"),(1,0,"Статус"),(1,2,"POST /notifications/id/read"),(2,3,"UPDATE read")])
]
# sequence source (PlantUML) and rendered numbered message table preserving order.
for name,participants,events in sequences:
    seq=['@startuml','hide footbox','skinparam monochrome true']
    for i,p in enumerate(participants):seq.append(f'participant "{p}" as P{i}')
    seq.extend(f'P{a} -> P{b}: {i}. {m}' for i,(a,b,m) in enumerate(events,1));seq.append('@enduml')
    (P/f'seq_{name}.puml').write_text('\n'.join(seq))
    # Graphviz sequence lifelines with one layer per message, invisible edges assign rows
    lines=['rankdir=TB; node [shape=box];']
    for i,p in enumerate(participants):lines.append(f'p{i} [label="{p}",group="g{i}"];')
    lines.append('{rank=same; '+';'.join(f'p{i}' for i in range(len(participants)))+';}')
    for k,(a,b,m) in enumerate(events):
        for j in range(len(participants)): lines.append(f'n{k}_{j} [label="",shape=point,width=.035,group="g{j}",color="#8CB1BD"];'+(f'p{j}' if k==0 else f'n{k-1}_{j}')+f' -> n{k}_{j} [arrowhead=none,style=dashed,color="#9DB7C1"];')
        lines.append('{rank=same; '+';'.join(f'n{k}_{j}' for j in range(len(participants)))+';}')
        lines.append(f'n{k}_{a}->n{k}_{b} [label="{k+1}. {m}",constraint=false];')
        for j in range(len(participants)-1):lines.append(f'n{k}_{j}->n{k}_{j+1} [style=invis,weight=100];')
    make('seq_'+name,'Sequence | '+name,'\n'.join(lines))
    lines=['rankdir=LR;']
    for i,p in enumerate(participants):lines.append(f'p{i} [label="{p}"];')
    for i,(a,b,m) in enumerate(events,1):lines.append(f'p{a}->p{b} [label="{i}. {m}"];')
    make('comm_'+name,'Communication | '+name,'\n'.join(lines))
