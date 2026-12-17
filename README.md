# FraudShield AI — SaaS starter
A multi-tenant fintech portfolio project for risk scoring, investigation, and transaction monitoring. It is a complete local starter, **not a production fraud prevention product**. It recommends actions; it never directly authorizes or blocks a payment. No payment provider or paid AI API is needed.

## 1. What is included

- Next.js App Router, TypeScript, Tailwind CSS, responsive dashboard.
- FastAPI JSON API and interactive OpenAPI documentation.
- PostgreSQL schema and Docker Compose development option; dependency-free SQLite database option for fast local testing.
- Two isolated demo businesses and one platform administrator.
- Cookie sessions, CSRF validation for authenticated mutations, scrypt password hashing, opaque hashed API keys, role and tenant checks, bounded inputs, rate-limit demonstration, audit events.
- Transaction simulator; configurable risk rules; random forest trained automatically from locally generated synthetic data; model diagnostics.
- Transaction filtering and paging, decision breakdown, per-currency transaction totals, review queue, case dispositions, key creation and revocation, tenant onboarding.
- Automated API integration test, Windows PowerShell setup and launch scripts.

## 2. Requirements (Windows 10/11)

1. Install Python 3.12 and its Windows launcher: https://www.python.org/downloads/
2. Install Node.js 22 LTS or a supported newer LTS and npm: https://nodejs.org/
3. Install VS Code: https://code.visualstudio.com/
4. Optional: Docker Desktop with Compose, or PostgreSQL, for the PostgreSQL database option.
5. Internet access is needed during dependency installation. After packages are installed, the local demo runs without external services.

Extract the ZIP to a writable path, e.g. `C:\log\FraudShield-AI`. In VS Code choose **File → Open Folder** and select the folder containing this README. Open Terminal → New Terminal (PowerShell).

Verify:

```powershell
node --version
npm.cmd --version
py -3.12 --version
```

### Quick setup (SQLite, no account or database server required)

Run from the project root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

This applies the execution-policy override only to that PowerShell process. It installs backend and frontend dependencies, creates the local database, and prints randomly generated demo passwords once. Save those passwords privately. The database stores password hashes, not plaintext. Existing databases are not reset by rerunning setup.

In terminal 1 (project root):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-backend.ps1
```

Open a second terminal at the root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-frontend.ps1
```

Open http://localhost:3000. The backend docs are at http://127.0.0.1:8000/docs and health check at http://127.0.0.1:8000/health. The first backend start trains a small model (a short delay is expected). Leave both terminals running. Stop each with Ctrl+C.

### Manual setup (alternative to scripts)

```powershell
cd backend
Copy-Item .env.example .env  # Only if .env does not already exist
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_demo.py
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

From a second terminal at the project root:

```powershell
cd frontend
Copy-Item .env.example .env.local  # Only if .env.local does not already exist
npm.cmd ci
npm.cmd run dev
```

Use `npm.cmd` rather than `npm` in PowerShell if script execution is restricted. No virtual environment activation is needed.

## 3. PostgreSQL (recommended for multi-user development)

Choose this before setup if you want your primary database to be PostgreSQL. SQLite and PostgreSQL are separate stores; switching the URL does not migrate any data.

### Local Docker Compose

Install Docker Desktop and start it. Review its licensing for your use. At the project root:

```powershell
$env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
docker compose up -d
$env:POSTGRES_PASSWORD
Copy-Item backend/.env.example backend/.env # Only if not already present
```

Edit `backend/.env` in VS Code:

```dotenv
DATABASE_URL=postgresql://fraudshield:REPLACE_WITH_YOUR_GENERATED_PASSWORD@127.0.0.1:5432/fraudshield
COOKIE_SECURE=false
SESSION_HOURS=8
```

Use the exact password printed in PowerShell. Do not commit it. If using a persistent existing Docker volume, use the original database password: changing the environment variable does not reset an existing PostgreSQL role. If port 5432 is in use, change the host port in compose.yaml and the corresponding DATABASE_URL.

Run the setup script above (it preserves .env), or rerun setup_demo.py against the new URL after dependencies are installed. The schema is created automatically. The demo setup seeds accounts into an empty database. Keep the Postgres container running while the backend operates.

For stopping Docker without deleting data: `docker compose stop`. Do not remove the volume unless you intend to delete all database data.

### Hosted PostgreSQL

Alternatively, create a PostgreSQL database with a provider such as Neon and paste its PostgreSQL connection string, including the required SSL options, into the backend's DATABASE_URL. No provider SDK is necessary. Use a separate database for demo testing. Start the backend and run seed only on a new demo database.

## 4. Sign-in and testing the application

Demo users:
- `analyst@northstar.test` — Northstar Commerce business.
- `analyst@harbor.test` — Harbor Retail business.
- `admin@fraudshield.test` — platform administrator.

Passwords are printed during setup; none are fixed in source. For a forgotten local SQLite demo password, stop the backend, rename the SQLite file to a backup location, and rerun setup to create a new demo database. This starts a fresh database, not a password recovery process. Never do this with production records.

### Business analyst workflow
1. Sign in as Northstar.
2. Overview → Generate 25 transactions with a suspicious pattern mix.
3. Transactions → filter by decision or case status. Select a transaction to inspect model signal, rule hits and input signals.
4. Cases → review a flagged transaction, mark cleared or confirmed, or re-open it. These are analyst labels, not automatic payment actions.
5. Rules → change a threshold, weight or enabled status and save; subsequent transactions use the new rule settings.
6. API keys → create a local test key, copy it once, then run the API example below.
7. Audit log → inspect changes; Model → inspect synthetic validation metrics.
8. Sign out and sign in as Harbor. Northstar transactions, rules, keys and cases are not accessible.

### Platform administrator workflow
Sign in as admin to view organization counts and platform audit events. Companies → enter a new company name, analyst email and strong initial password to onboard another business. The administrator cannot submit transactions or edit individual business rules via their platform role. In this starter the administrator is trusted to view global audit metadata. No self-registration or public admin bootstrap endpoint exists.

## 5. Integration API (PowerShell)

Create an API key from the business dashboard. Do not paste secrets into a public repository, screenshot, or shared logs. Run in PowerShell:

```powershell
$key = Read-Host "Paste your test API key"
$headers = @{ Authorization = "Bearer $key" }
$body = @{
  external_id = "demo-" + [guid]::NewGuid().ToString("N")
  amount_cents = 12900
  currency = "USD"
  channel = "web"
  new_device = $false
  country_mismatch = $false
  failed_logins = 0
  transactions_10m = 1
  account_age_days = 365
} | ConvertTo-Json
$result = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/v1/transactions" -Headers $headers -ContentType "application/json" -Body $body
$result | ConvertTo-Json -Depth 8
Remove-Variable key,headers
```

Amounts use integer minor units (cents for supported currencies USD, AED, EUR, GBP). All fields are synthetic or derived signals: do not send card numbers, CVV, personal names, addresses, device fingerprints, or bank account numbers. The schema rejects unknown fields. Clients must assign a unique external_id per tenant. Retries with identical values return the existing score; retries with different values return 409. An API key can only ingest transactions for its own company, not access administrative data. Revoked API keys fail authentication.

| Endpoint | Access | Purpose |
|---|---|---|
| GET /health | Public | Database and API health |
| POST /auth/login | Dashboard | Create session (requires X-FraudShield-Client: dashboard) |
| GET /auth/me | Session | Current account and CSRF token |
| POST /auth/logout | Session + CSRF | End session |
| POST /v1/transactions | Bearer API key | Ingest and return a risk recommendation |
| GET /business/summary | Analyst | Company counts and currency totals |
| GET /business/transactions | Analyst | Filtered/paginated transaction list |
| GET /business/transactions/{id} | Analyst | Transaction signals and reasons |
| PATCH /business/transactions/{id}/review | Analyst + CSRF | Update case disposition |
| POST /business/simulate | Analyst + CSRF | Generate synthetic transactions |
| GET /business/rules | Analyst | List assigned rules |
| PATCH /business/rules/{id} | Analyst + CSRF | Update rule |
| GET /business/keys | Analyst | List keys without secrets |
| POST /business/keys | Analyst + CSRF | Create ingestion key |
| DELETE /business/keys/{id} | Analyst + CSRF | Revoke ingestion key |
| GET /business/audit | Analyst | Tenant audit events |
| GET /admin/summary | Admin | Platform totals, organizations, audit |
| POST /admin/companies | Admin + CSRF | Create tenant and analyst |
| GET /model | Session | Synthetic evaluation results |

The Next.js server proxies /api/* to FastAPI so dashboard cookies use a same-origin connection. For browser requests, authenticated mutations must include X-CSRF-Token from /auth/me. Session tokens are HttpOnly cookies; password and API key plaintext are never persisted by the application.

## 6. Detection method

Each enabled rule compares a transaction signal to threshold. Account age uses <=; other fields use >=. Rule weights are added and capped at 100. The default amount rule uses 150000 cents in the transaction's currency; this is a simple nominal amount heuristic, not FX normalized.

A scikit-learn RandomForestClassifier learns six numeric/boolean features from 2,400 generated examples with noisy synthetic labels. A stratified 75/25 split measures average precision (PR-AUC proxy), precision and recall on synthetic holdout data. On backend startup the model trains locally and caches in memory. No downloaded model or untrusted pickle is loaded. The final risk score is the capped rule sum plus up to 30 model points, capped at 100. Decisions are:

- 0–39: approve recommendation
- 40–79: review recommendation
- 80–100: block recommendation

These are illustrative thresholds, not a real-world fraud probability or validated detection rates. A transaction may be flagged even if legitimate. Real model development requires representative, permissioned, privacy-reviewed labels, time-separated validation, calibration, error and bias analysis, and periodic drift monitoring.

## 7. Architecture and schema

Browser -> Next.js (same-origin /api proxy) -> FastAPI -> PostgreSQL or SQLite
FastAPI -> configurable rules + trained random forest -> stored risk recommendation -> analyst review

```
FraudShield-AI/
  frontend/
    app/page.tsx      dashboard and login
    app/globals.css   Tailwind and dashboard styles
    next.config.mjs   API proxy
  backend/
    main.py           API endpoints
    db.py             connection and initial schema
    security.py       auth, role checks, hashing and audit
    engine.py         transaction validation, synthetic ML, scoring
    setup_demo.py     local demo accounts
    tests/test_app.py integration tests
  scripts/            Windows setup and start scripts
  compose.yaml        local PostgreSQL
```

Database tables: companies, users, sessions, api_keys, rules, transactions, audit. Tenant-owned records use company_id; transaction uniqueness is tenant + external_id. The starter uses initial schema creation, not a migration framework. Add migrations before evolving a shared database.

## 8. Tests and development checks

From backend, after setup:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The included suite uses a temporary SQLite database and covers login, role separation, CSRF, cross-tenant access controls, simulation, rule edits, key lifecycle, ingest idempotency/conflicts, rejection of unknown card fields, case review, onboarding and logout. It does not test live PostgreSQL or distributed rate limiting.

From frontend:

```powershell
npm.cmd run typecheck
npm.cmd run build
```

Before publishing, run both frontend checks and run the same business workflow manually with a separate PostgreSQL development database.

## 9. Free-first deployment strategy

Local development has no service charges and works without cloud accounts. Use Git and a GitHub repository for source control; keep .env files, local databases and node_modules out of Git. Candidate managed hosts: Vercel for Next.js, Render for FastAPI, and Neon for PostgreSQL. Check their current official pricing, resource limits, sleep/cold starts, region availability and commercial-use terms before deploying; free tiers can change and may be limited to noncommercial work. No deployment has been performed by this package.

- Backend: root directory backend; build command `pip install -r requirements.txt`; start command `uvicorn main:app --host 0.0.0.0 --port $PORT`; use a hosted PostgreSQL URL; set COOKIE_SECURE=true.
- Frontend: root directory frontend; use the Next.js preset; set API_BACKEND_URL to the HTTPS backend origin (not a NEXT_PUBLIC variable). Keep this server-only and rebuild after URL changes.
- Use a private admin bootstrap process and unique credentials. Do not launch setup_demo.py against a production database or expose demo credentials. The initial demo accounts are intended only for a private prototype.
- Configure HTTPS, service-to-service controls, gateway rate limits and production secrets before exposing the service.
- If your service provider does not offer a shell on its chosen plan, use a private trusted machine connected to the development database to initialize the demo schema and accounts rather than exposing an initialization endpoint.

## 10. Production readiness checklist

This source is a learning/portfolio starter, not a certified security or payment system. The demo includes a single-process rate limiter (not distributed or proxy-aware), basic tenant authorization but not database-level row security, no MFA/SSO, no password reset, no invitation lifecycle, no external email alerts, no background worker/queue, no billing or webhook delivery, no backups or retention schedule, and no real payment connector. Audit events are database records, not tamper-proof logs. There is no automatic transaction rejection in a real payment system.

Prior to handling real events: independent security review and penetration testing; trusted TLS gateway with request limits and distributed throttling; production identity and recovery; strict roles and database isolation; safe migrations and backups; monitoring, alerting and incident response; model/data governance; applicable legal and payment compliance assessment. Do not present synthetic test metrics as real fraud prevention performance.

## 11. Common problems

- `py` not recognized: install Python and Python launcher, or use your installed Python executable to create the venv.
- `npm.cmd` not recognized: install Node LTS, restart VS Code.
- Port already in use: stop the conflicting app; if changing backend port, update frontend/.env.local and restart frontend.
- Dashboard says API unavailable: ensure FastAPI is running and /health returns ok; restart Next after changing its environment.
- Invalid database URL/connection: check .env, SSL requirements and database credentials; use SQLite for a first run if desired.
- Can't sign in after using hosted HTTPS settings locally: set COOKIE_SECURE=false only for local HTTP and restart backend.
- No transactions: sign in with analyst (not admin) and generate a simulation.
- Company names not shared: each tenant has its own data by design.
