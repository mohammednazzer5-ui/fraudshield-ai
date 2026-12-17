"""Illustrative fraud risk engine. Synthetic training labels are NOT real fraud."""
from functools import lru_cache
import random
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import average_precision_score, precision_score, recall_score
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal
from uuid import uuid4

FIELDS = ("amount_cents","new_device","country_mismatch","failed_logins","transactions_10m","account_age_days")
DEFAULT_RULES = [
    ("amount_cents", 150000, 20), ("new_device", 1, 15),
    ("country_mismatch", 1, 25), ("failed_logins", 3, 20),
    ("transactions_10m", 5, 25), ("account_age_days", 7, 15),
]
LABELS = {"amount_cents":"Unusual transaction amount","new_device":"New device","country_mismatch":"Country mismatch","failed_logins":"Repeated failed logins","transactions_10m":"High transaction velocity","account_age_days":"Recently opened account"}
class Transaction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    external_id: str = Field(min_length=1,max_length=80,pattern=r"^[A-Za-z0-9_.:-]+$")
    amount_cents: int = Field(ge=1,le=100_000_000,strict=True)
    currency: Literal["USD","AED","EUR","GBP"]="USD"
    channel: Literal["web","mobile","pos"]="web"
    new_device: bool=False
    country_mismatch: bool=False
    failed_logins: int=Field(default=0,ge=0,le=100,strict=True)
    transactions_10m: int=Field(default=1,ge=1,le=1000,strict=True)
    account_age_days: int=Field(default=365,ge=0,le=36500,strict=True)

def synthetic(rng, suspicious=False):
    return Transaction(external_id=str(uuid4()),amount_cents=rng.randint(500,450000 if suspicious else 30000),
       new_device=rng.random() < (.65 if suspicious else .12),
       country_mismatch=rng.random() < (.55 if suspicious else .04),
       failed_logins=rng.randint(0,7 if suspicious else 1),
       transactions_10m=rng.randint(2,14) if suspicious else rng.randint(1,3),
       account_age_days=rng.randint(0,40) if suspicious else rng.randint(10,1800),
       channel=rng.choice(["web","mobile","pos"]))

def vector(t):
    return [int(getattr(t,k)) for k in FIELDS]

@lru_cache(maxsize=1)
def trained():
    rng=random.Random(42)
    x,y=[],[]
    for _ in range(2400):
        label=int(rng.random()<.13)
        x.append(vector(synthetic(rng,bool(label))))
        y.append(label if rng.random()>.025 else 1-label)
    a,b,c,d=train_test_split(x,y,test_size=.25,random_state=42,stratify=y)
    model=RandomForestClassifier(n_estimators=60,max_depth=7,min_samples_leaf=5,random_state=42,n_jobs=1)
    model.fit(a,c)
    prob=model.predict_proba(b)[:,1]
    pred=prob>=.5
    metrics={"training_rows":len(a),"test_rows":len(b),"pr_auc":round(float(average_precision_score(d,prob)),3),"precision":round(float(precision_score(d,pred,zero_division=0)),3),"recall":round(float(recall_score(d,pred,zero_division=0)),3),"dataset":"Synthetic demonstration only"}
    return model,metrics

def score_transaction(t,rules):
    hits=[]; rule_score=0
    for rule in rules:
        if not rule["enabled"]: continue
        field=rule["field"]
        value=getattr(t,field)
        match=value<=rule["threshold"] if field=="account_age_days" else value>=rule["threshold"]
        if match:
            rule_score+=rule["weight"]
            hits.append({"label":LABELS[field],"weight":rule["weight"]})
    ml=float(trained()[0].predict_proba([vector(t)])[0,1])
    # Rule score remains decisive; model contributes up to 30 points.
    score=min(100, min(100,rule_score)+round(30*ml))
    decision="block" if score>=80 else "review" if score>=40 else "approve"
    return score,round(ml,4),hits,decision
