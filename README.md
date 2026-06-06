# BEO Meeting

BEO Meeting is the Vue + Python rebuild of the legacy meeting management application.

Target stack:

- Vue 3 + Vite + Element Plus
- FastAPI + SQLAlchemy 2.x
- PostgreSQL
- Layered backend design: routers, schemas, services, repositories, models, domains, integrations

## PostgreSQL

Default local database URL:

```text
postgresql+psycopg://postgres:123456@127.0.0.1:5432/beo_meeting
```

Default login:

```text
admin / 123456
```

## API Response

JSON business APIs use one response envelope:

```json
{
  "success": true,
  "code": "OK",
  "message": "操作成功",
  "data": {}
}
```

Download and preview endpoints return file streams on success; errors still use the same JSON envelope.

## Logs

Application logs are written to `data/logs/app.log` and console. Logs include request start/end, errors and key business actions such as login, Topic review, agenda update and attachment operations.

## Current Modules

- Meeting list/detail, Topic review, agenda board and attachments
- Meeting minutes
- User and group management
- Database audit logs

## Backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
copy ..\.env.example ..\.env
.\venv\Scripts\python.exe -m app.scripts.init_db
.\venv\Scripts\python.exe app\scripts\upgrade_schema.py
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8002
```

## Frontend

```powershell
cd frontend
npm install
npm run dev
```

## Verification

```powershell
$env:PYTHONPATH='C:\Workspace\BEO-Meeting-App-Main\backend'
.\backend\venv\Scripts\python.exe -m pytest backend\tests -q
cd frontend
npm run build
```

生产部署和回归检查见 [docs/production-checklist.md](docs/production-checklist.md)。

If the system `node` command is blocked by WindowsApps, this workspace can use the bundled Node path that was used during verification:

```powershell
$node='C:\Users\dongxiaoqiang\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe'
$env:PATH='C:\Users\dongxiaoqiang\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin;' + $env:PATH
& $node '.tools\npm\bin\npm-cli.js' --prefix frontend run build
```
