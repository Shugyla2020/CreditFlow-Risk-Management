from sklearn.base import BaseEstimator,TransformerMixin
import numpy as np
import pandas as pd
class CreditFeatures(BaseEstimator,TransformerMixin):
    """Financial/history features built only from historical covariates."""
    def fit(self,X,y=None):return self
    def transform(self,X):
        X=X.copy()
        bills=[f'BILL_AMT{i}' for i in range(1,7)]
        pays=[f'PAY_AMT{i}' for i in range(1,7)]
        status=['PAY_0','PAY_2','PAY_3','PAY_4','PAY_5','PAY_6']
        X['mean_bill']=X[bills].mean(axis=1)
        X['mean_payment']=X[pays].mean(axis=1)
        X['max_delay']=X[status].max(axis=1)
        X['delay_count']=(X[status]>0).sum(axis=1)
        X['utilization']=X['BILL_AMT1']/X['LIMIT_BAL'].replace(0,np.nan)
        X['payment_to_bill']=X['mean_payment']/X['mean_bill'].abs().replace(0,np.nan)
        return X.replace([np.inf,-np.inf],np.nan)
