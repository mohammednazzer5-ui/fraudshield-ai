import os, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from db import db,init_db
from setup_demo import create_tenant
from security import uid,hash_password
from main import app

class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        os.environ["DATABASE_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"test.db")
        os.environ["COOKIE_SECURE"]="false"
        init_db()
        with db() as d:
            cls.a=create_tenant(d,"A","a@example.test","test-only-password-a")
            cls.b=create_tenant(d,"B","b@example.test","test-only-password-b")
            d.execute("INSERT INTO users VALUES (?,?,?,?,?)",(uid(),None,"admin@example.test",hash_password("test-only-admin-password"),"admin"))
        cls.ctx=TestClient(app)
        cls.ctx.__enter__()
    @classmethod
    def tearDownClass(cls):
        cls.ctx.__exit__(None,None,None)
        cls.tmp.cleanup()
    def login(self,email,password):
        client=TestClient(app)
        r=client.post("/auth/login",json={"email":email,"password":password},headers={"X-FraudShield-Client":"dashboard"})
        self.assertEqual(r.status_code,200,r.text)
        client.headers["X-CSRF-Token"]=r.json()["csrf"]
        return client
    def test_workflow(self):
        a=self.login("a@example.test","test-only-password-a")
        b=self.login("b@example.test","test-only-password-b")
        admin=self.login("admin@example.test","test-only-admin-password")
        self.assertEqual(TestClient(app).get("/business/summary").status_code,401)
        self.assertEqual(a.get("/admin/summary").status_code,403)
        self.assertEqual(admin.get("/business/summary").status_code,403)
        self.assertEqual(a.post("/business/simulate",json={"count":1},headers={"X-CSRF-Token":"wrong"}).status_code,403)
        sim=a.post("/business/simulate",json={"count":12,"suspicious_rate":1})
        self.assertEqual(sim.status_code,200,sim.text)
        tx=a.get("/business/transactions").json()
        self.assertEqual(tx["total"],12)
        self.assertEqual(b.get("/business/transactions").json()["total"],0)
        self.assertEqual(b.get("/business/transactions/"+tx["items"][0]["id"]).status_code,404)
        self.assertEqual(sum(a.get("/business/summary").json()["counts"].values()),12)
        rule=a.get("/business/rules").json()[0]
        self.assertEqual(b.patch("/business/rules/"+rule["id"],json={"threshold":1,"weight":1,"enabled":True}).status_code,404)
        self.assertEqual(a.patch("/business/rules/"+rule["id"],json={"threshold":rule["threshold"],"weight":50,"enabled":True}).status_code,200)
        key=a.post("/business/keys",json={"name":"test"}).json()
        self.assertNotIn("token",a.get("/business/keys").json()[0])
        self.assertEqual(b.delete("/business/keys/"+key["id"]).status_code,404)
        payload={"external_id":"test-order","amount_cents":500000,"new_device":True,"country_mismatch":True,"transactions_10m":12,"failed_logins":7,"account_age_days":0}
        h={"Authorization":"Bearer "+key["token"]}
        api=TestClient(app)
        self.assertEqual(api.post("/v1/transactions",json=payload).status_code,401)
        self.assertEqual(api.post("/v1/transactions",json={**payload,"card_number":"TEST"},headers=h).status_code,422)
        r=api.post("/v1/transactions",json=payload,headers=h)
        self.assertEqual(r.status_code,200,r.text)
        t=r.json()
        self.assertEqual(t["decision"],"block")
        self.assertEqual(api.post("/v1/transactions",json=payload,headers=h).json()["id"],t["id"])
        self.assertEqual(api.post("/v1/transactions",json={**payload,"amount_cents":2},headers=h).status_code,409)
        self.assertEqual(b.patch("/business/transactions/"+t["id"]+"/review",json={"status":"confirmed"}).status_code,404)
        self.assertEqual(a.patch("/business/transactions/"+t["id"]+"/review",json={"status":"confirmed"}).status_code,200)
        self.assertEqual(a.get("/business/transactions/"+t["id"]).json()["status"],"confirmed")
        self.assertEqual(a.delete("/business/keys/"+key["id"]).status_code,200)
        self.assertEqual(api.post("/v1/transactions",json=payload,headers=h).status_code,401)
        self.assertEqual(admin.get("/admin/summary").json()["transactions"],13)
        self.assertEqual(admin.post("/admin/companies",json={"name":"C","email":"c@example.test","password":"test-only-password-c"}).status_code,200)
        self.assertEqual(len(admin.get("/admin/summary").json()["companies"]),3)
        self.assertGreater(len(a.get("/business/audit").json()),0)
        self.assertEqual(a.get("/model").status_code,200)
        self.assertEqual(a.post("/auth/logout").status_code,200)
        self.assertEqual(a.get("/auth/me").status_code,401)

if __name__=="__main__": unittest.main()
