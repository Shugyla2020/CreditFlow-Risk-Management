"""Reproducible UCI pipeline. Run ONLY after choosing/authorizing UCI source.
No synthetic training or sample metrics are generated.
"""
from pathlib import Path
import argparse,json,hashlib,zipfile,urllib.request
import numpy as np,pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.stats import mannwhitneyu, ks_2samp
from sklearn.model_selection import train_test_split, StratifiedKFold, GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.metrics import (accuracy_score,precision_score,recall_score,f1_score,roc_auc_score,average_precision_score,brier_score_loss,confusion_matrix,roc_curve,precision_recall_curve)
from sklearn.inspection import permutation_importance
from xgboost import XGBClassifier
import joblib
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ml.feature_transform import CreditFeatures
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'ml'; DATA=ROOT/'data'; PLOTS=OUT/'plots'; PLOTS.mkdir(exist_ok=True)
TARGET='default payment next month'
FEATURES=['LIMIT_BAL','PAY_0','PAY_2','PAY_3','PAY_4','PAY_5','PAY_6']+[f'BILL_AMT{i}' for i in range(1,7)]+[f'PAY_AMT{i}' for i in range(1,7)]
SENSITIVE=['SEX','EDUCATION','MARRIAGE','AGE']
URL='https://archive.ics.uci.edu/static/public/350/default+of+credit+card+clients.zip'
def load_data(path):
    if path.suffix=='.xls': raw=pd.read_excel(path,header=1)
    else: raw=pd.read_csv(path)
    raw=raw.rename(columns={'default.payment.next.month':TARGET,'default_payment_next_month':TARGET,'PAY_1':'PAY_0'})
    if set(FEATURES+[TARGET])-set(raw.columns): raise ValueError('Unexpected dataset schema')
    return raw
def make_features(raw):
    x=raw[FEATURES].copy()
    # derived features are computed during data loading? Keep inference raw features exact for strategy; add via pipeline transformer.
    return x
def saveplot(name):
    plt.tight_layout();plt.savefig(PLOTS/(name+'.png'),dpi=155,bbox_inches='tight');plt.close()
def metrics(y,p,t):
    pred=p>=t; auc=roc_auc_score(y,p)
    return dict(accuracy=accuracy_score(y,pred),precision=precision_score(y,pred,zero_division=0),recall=recall_score(y,pred,zero_division=0),f1=f1_score(y,pred,zero_division=0),roc_auc=auc,pr_auc=average_precision_score(y,p),gini=2*auc-1,ks=ks_2samp(p[y==0],p[y==1]).statistic,brier=brier_score_loss(y,p))
def train(path):
    raw=load_data(path); n=len(raw); missing=raw.isna().sum().to_dict()
    duplicate=int(raw.duplicated(subset=FEATURES+SENSITIVE+[TARGET]).sum())
    d=raw.drop_duplicates(subset=FEATURES+SENSITIVE+[TARGET]).dropna(subset=[TARGET]).copy()
    d.to_csv(DATA/'uci_clean.csv',index=False)
    X=make_features(d); y=d[TARGET].astype(int)
    idx_train,idx_test=train_test_split(np.arange(len(d)),test_size=.2,stratify=y,random_state=42)
    idx_fit,idx_val=train_test_split(idx_train,test_size=.25,stratify=y.iloc[idx_train],random_state=42)
    Xfit,Xval,Xtest=X.iloc[idx_fit],X.iloc[idx_val],X.iloc[idx_test];yf,yv,yt=y.iloc[idx_fit],y.iloc[idx_val],y.iloc[idx_test]
    # 60% fit /20% validation /20% untouched test. Inner CV tuning on fit, calibration on validation split via CV within fit.
    cv=StratifiedKFold(n_splits=3,shuffle=True,random_state=42)
    candidates={
      'Logistic Regression':(LogisticRegression(max_iter=1000,random_state=42),{'model__C':[.1,1,10]}),
      'Decision Tree':(DecisionTreeClassifier(random_state=42),{'model__max_depth':[3,5,8],'model__min_samples_leaf':[30,100]}),
      'Random Forest':(RandomForestClassifier(n_estimators=100,n_jobs=2,random_state=42),{'model__max_depth':[5,9],'model__min_samples_leaf':[10,40]}),
      'Gradient Boosting':(GradientBoostingClassifier(n_estimators=100,random_state=42),{'model__max_depth':[2,3],'model__learning_rate':[.05,.1]}),
      'XGBoost':(XGBClassifier(n_estimators=120,n_jobs=2,random_state=42,eval_metric='logloss'),{'model__max_depth':[3,5],'model__learning_rate':[.05,.1]})
    }
    models={}; validation={}; predictions={}; thresholds={}; result=[];params={}
    for name,(est,grid) in candidates.items():
        pipe=Pipeline([('features',CreditFeatures()),('impute',SimpleImputer(strategy='median')),('scale',StandardScaler()),('model',est)])
        tuned=GridSearchCV(pipe,grid,scoring='roc_auc',cv=cv,n_jobs=2,refit=True).fit(Xfit,yf)
        calibrated=CalibratedClassifierCV(tuned.best_estimator_,method='sigmoid',cv=cv).fit(Xfit,yf)
        pv=calibrated.predict_proba(Xval)[:,1];pt=calibrated.predict_proba(Xtest)[:,1]
        # Illustrative FN costs 5, FP costs 1; validation only
        tt=np.arange(.05,.76,.01); losses=[5*((yv==1)&(pv<t)).sum()+((yv==0)&(pv>=t)).sum() for t in tt]
        t=float(tt[int(np.argmin(losses))]);thresholds[name]=t
        validation[name]={'auc':float(roc_auc_score(yv,pv)),'loss':int(min(losses))}
        models[name]=calibrated;predictions[name]=pt;params[name]={'cv_auc':float(tuned.best_score_),'params':tuned.best_params_}
        result.append({'model':name,**{k:float(v) for k,v in metrics(yt,pt,t).items()}})
    # Selection based only on validation cost; tie-break AUC.
    best=min(validation,key=lambda n:(validation[n]['loss'],-validation[n]['auc']))
    model=models[best]; pt=predictions[best];pv=model.predict_proba(Xval)[:,1]; t=thresholds[best]
    high=float(max(t+.02,np.quantile(pv,.80))); high=min(.99,high)
    (OUT/'policy.json').write_text(json.dumps({'low_threshold':t,'high_threshold':high},indent=2))
    joblib.dump({'model':model,'features':FEATURES,'baseline':Xfit.median().to_dict(),'version':'uci-350-v1'},OUT/'model.joblib')
    (OUT/'features.json').write_text(json.dumps([{'name':c,'label':c,'description':'NTD' if c=='LIMIT_BAL' or c.startswith(('BILL','PAY_AMT')) else 'История просрочки, код UCI'} for c in FEATURES],ensure_ascii=False,indent=2))
    sns.set_theme(style='whitegrid',palette='crest')
    plt.figure(figsize=(6,3.6));sns.countplot(x=y);plt.xlabel('Default next month');saveplot('class_balance')
    plt.figure(figsize=(7,4));sns.histplot(data=d,x='LIMIT_BAL',hue=TARGET,bins=50,element='step',stat='density',common_norm=False);plt.xlabel('Credit limit, NTD');saveplot('limit_distribution')
    plt.figure(figsize=(8,4));sns.boxplot(data=d,x=TARGET,y='BILL_AMT1',showfliers=False);plt.ylabel('Latest bill, NTD');saveplot('bill_boxplot')
    for method in ('pearson','spearman'):
        plt.figure(figsize=(12,10));sns.heatmap(d[FEATURES+[TARGET]].corr(method=method),cmap='vlag',vmin=-1,vmax=1);saveplot('corr_'+method)
    plt.figure(figsize=(7,5))
    for name,p in predictions.items():
        fpr,tpr,_=roc_curve(yt,p);plt.plot(fpr,tpr,label=f'{name} ({roc_auc_score(yt,p):.3f})')
    plt.plot([0,1],[0,1],'--',color='gray');plt.xlabel('FPR');plt.ylabel('TPR');plt.legend(fontsize=7);saveplot('roc')
    plt.figure(figsize=(7,5))
    for name,p in predictions.items():
        prec,rec,_=precision_recall_curve(yt,p);plt.plot(rec,prec,label=name)
    plt.axhline(yt.mean(),color='gray',ls='--');plt.xlabel('Recall');plt.ylabel('Precision');plt.legend(fontsize=7);saveplot('precision_recall')
    plt.figure(figsize=(7,5));plt.plot([0,1],[0,1],'--',color='gray')
    for name,p in predictions.items():
        f,mean=calibration_curve(yt,p,n_bins=10,strategy='quantile');plt.plot(mean,f,marker='o',label=name)
    plt.xlabel('Predicted probability');plt.ylabel('Observed event rate');plt.legend(fontsize=7);saveplot('calibration')
    plt.figure(figsize=(5,4));sns.heatmap(confusion_matrix(yt,pt>=t),annot=True,fmt='d',cmap='crest');plt.xlabel('Predicted');plt.ylabel('Actual');saveplot('confusion')
    plt.figure(figsize=(9,4));pd.DataFrame(result).set_index('model')[['roc_auc','pr_auc','f1']].plot.bar(ax=plt.gca());plt.ylim(0,1);plt.xticks(rotation=15);saveplot('models')
    perm=permutation_importance(model,Xtest,yt,scoring='roc_auc',n_repeats=3,random_state=42,n_jobs=2)
    imp=pd.Series(perm.importances_mean,index=FEATURES).sort_values()
    plt.figure(figsize=(7,5));imp.tail(12).plot.barh();saveplot('importance')
    shap_status='not run'
    try:
        import shap
        bg=Xfit.sample(40,random_state=42); explain=Xtest.sample(30,random_state=42)
        explainer=shap.Explainer(lambda z:model.predict_proba(pd.DataFrame(z,columns=FEATURES))[:,1],bg,algorithm='permutation')
        explanation=explainer(explain,max_evals=2*len(FEATURES)+1)
        shap.plots.bar(explanation,show=False);saveplot('shap');shap_status='completed; 30 held-out samples, 40 background'
    except Exception as exc: shap_status='failed: '+str(exc)
    # Sensitive attributes are excluded from features, not from audit grouping.
    fair=[]
    for group in ('SEX','AGE'):
        g=d.iloc[idx_test][group]; g=pd.cut(g,[0,30,45,60,100]).astype(str) if group=='AGE' else g
        for value in sorted(g.unique(),key=str):
            mask=(g==value).to_numpy()
            if mask.sum()<40 or len(np.unique(yt[mask]))<2: continue
            m=metrics(yt[mask],pt[mask],t);fair.append({'attribute':group,'group':str(value),'n':int(mask.sum()),'recall':float(m['recall']),'fpr':float(((pt[mask]>=t)&(yt[mask]==0)).sum()/(yt[mask]==0).sum()),'mean_prediction':float(pt[mask].mean())})
    u=mannwhitneyu(d.loc[y==0,'LIMIT_BAL'],d.loc[y==1,'LIMIT_BAL'],alternative='two-sided')
    result_json={'ready':True,'source':'UCI 350; Taiwan, 2005; CC BY 4.0','rows':int(len(d)),'original_rows':int(n),'positive_rate':float(y.mean()),'duplicates':duplicate,'missing':{k:int(v) for k,v in missing.items()},'fit_rows':len(idx_fit),'validation_rows':len(idx_val),'test_rows':len(idx_test),'best':best,'threshold':t,'high_threshold':high,'metrics':result,'validation':validation,'parameters':params,'hypothesis':{'test':'Mann-Whitney LIMIT_BAL by target','U':float(u.statistic),'p':float(u.pvalue)},'fairness':fair,'shap':shap_status,'importance':imp.to_dict()}
    (OUT/'results.json').write_text(json.dumps(result_json,ensure_ascii=False,indent=2))
    pd.DataFrame(result).to_csv(OUT/'metrics.csv',index=False)
    pd.DataFrame({'index':idx_test,'actual':yt.to_numpy(),**predictions}).to_csv(OUT/'test_predictions.csv',index=False)
    (OUT/'preprocessing_log.json').write_text(json.dumps({'hash_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'missing':missing,'duplicates_removed':duplicate,'excluded_features':SENSITIVE+['ID'],'split_seed':42,'clean_rows':len(d)},indent=2,default=int))
    print(json.dumps(result_json,ensure_ascii=False,indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--source',required=True,choices=['uci-350']);ap.add_argument('--file',type=Path);ap.add_argument('--download',action='store_true');a=ap.parse_args()
    if a.download:
        DATA.mkdir(exist_ok=True); z=DATA/'uci350.zip';urllib.request.urlretrieve(URL,z)
        with zipfile.ZipFile(z) as f:
            name=next(n for n in f.namelist() if n.endswith('.xls'));p=DATA/'uci_original.xls';p.write_bytes(f.read(name))
    elif a.file:p=a.file
    else:ap.error('Supply authorized --file or explicitly --download.')
    train(p)
