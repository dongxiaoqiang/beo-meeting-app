# BEO Meeting 生产化检查清单

## 环境变量

1. 复制 `.env.example` 为 `.env`，至少修改 `BEO_SECRET_KEY`、`BEO_DATABASE_URL`、`BEO_TOOL_SERVER_TOKEN`。
2. `BEO_DEFAULT_ADMIN_PASSWORD` 只用于首次初始化默认管理员；生产首登后应立即修改密码。
3. 真实邮件暂不启用时保持 `BEO_NOTIFICATION_EMAIL_MODE=local`，系统仍会记录邮件投递闭环状态。
4. 前端如与后端同域部署，保留 `VITE_API_BASE_URL=/api`；跨域部署时改成后端完整地址。

## 数据库

```powershell
cd C:\Workspace\BEO-Meeting-App-Main
$env:PYTHONPATH='C:\Workspace\BEO-Meeting-App-Main\backend'
.\backend\venv\Scripts\python.exe -m app.scripts.init_db
.\backend\venv\Scripts\python.exe backend\app\scripts\upgrade_schema.py
```

`init_db` 负责首次建表和默认数据，`upgrade_schema.py` 可重复执行，用于补新增字段和索引。

## 后端启动

```powershell
cd C:\Workspace\BEO-Meeting-App-Main\backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8002
```

验证：

```powershell
Invoke-RestMethod http://127.0.0.1:8002/api/meta/health
```

## 前端构建

```powershell
cd C:\Workspace\BEO-Meeting-App-Main\frontend
npm install
npm run build
```

构建产物在 `frontend/dist`。路由使用 history 模式，反向代理需要把未知前端路径回退到 `index.html`。

## 回归重点

- 会前：创建会议、维护具体会议时间、参会人、材料截止、Review 截止、议程锁定。
- 会中：进入 Live 页面、开始会议、切换 Topic、计时、记录决议和行动项。
- 会后：结束会议、纪要保存、参会人会后可见、行动项负责人推进状态。
- 通知：站内通知、邮件投递记录、未读数、我的会议聚合。
- 权限：参会人在会议结束前不应看到会议详情；会议完成或存在实际结束时间后才可查看会后内容。
