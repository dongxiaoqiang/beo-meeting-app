# BEO Meeting Rebuild Plan

## Scope

This project rebuilds the legacy Flask/Jinja meeting management app as BEO Meeting.

The target parity scope includes auth, users, groups, meetings, topics, agenda board, attachments, AI Workshop, read-only Copilot, admin config, audit logs and activity statistics.

## Architecture

Backend follows a Java-like layering:

- `api/routers`: HTTP controllers only
- `api/responses`: unified JSON response helpers
- `schemas`: request/response DTOs
- `services`: business rules and workflow state changes
- `repositories`: persistence queries
- `models`: SQLAlchemy ORM
- `domains`: constants, normalizers and state machine helpers
- `integrations`: Zhishu, kkFileView, decryption and attachment text extraction

Frontend follows Vue feature layering:

- `api`: HTTP clients and unified response unwrapping
- `stores`: Pinia state
- `layouts`: shared shell
- `views`: route-level pages
- `components`: reusable UI units
- `styles`: BEO theme

## API Contract

All JSON business APIs return:

```json
{
  "success": true,
  "code": "OK",
  "message": "操作成功",
  "data": {}
}
```

The frontend `http` interceptor unwraps `data` for business callers and shows `message` for failures.

## Application Logs

Application logs are configured in `core/logging.py` and written to `data/logs/app.log`. Current coverage:

- request start/end with request id, path, status and duration
- unified HTTP, validation and unhandled exceptions
- login success/failure
- Topic create/update/submit/withdraw/approve/reject
- agenda batch update
- attachment upload/access/delete

## Known Legacy Fixes Carried Forward

- The product brand is BEO Meeting across the rebuilt application.
- `submitted` topics are locked for editing.
- Completed meetings are not selectable for new submissions.
- Open submissions use `requested_meeting_id = null`, so they can appear in multiple agenda pools.
- Attachment storage uses one shared bucket strategy for upload, download, preview and future text extraction.
- Attachment directories are moved only after agenda optimistic-lock and ordering checks pass.
