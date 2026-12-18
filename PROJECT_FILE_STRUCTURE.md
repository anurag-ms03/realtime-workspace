# Project File Structure

## Repository Root
```text
realtime-workspace/
├── .github/
│   └── workflows/
├── backend/
├── frontend/
├── infra/
├── docker-compose.yml
├── README.md
├── PROJECT_CONTEXT.md
├── PROJECT_DOCUMENTATION.md
└── PROJECT_FILE_STRUCTURE.md
```

## Backend
```text
backend/
├── .env
├── alembic.ini
├── requirements.txt
├── celerybeat-schedule
├── celerybeat-schedule-shm
├── celerybeat-schedule-wal
├── alembic/
│   ├── env.py
│   ├── README
│   ├── script.py.mako
│   └── versions/
│       ├── 029c4f8fd3b7_create_users_table.py
│       ├── 9e084ff8593d_add_composite_indexes_for_membership_.py
│       └── aa70f681787a_add_workspace_project_task_audit_models.py
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── deps.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── auth.py
│   │       ├── router.py
│   │       └── workspaces.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── cache.py
│   │   ├── celery_app.py
│   │   ├── config.py
│   │   ├── email.py
│   │   ├── logging.py
│   │   ├── rate_limit.py
│   │   ├── redis_client.py
│   │   ├── security.py
│   │   ├── token_blacklist.py
│   │   └── verification.py
│   ├── db/
│   │   ├── __init__.py
│   │   └── session.py
│   ├── events/
│   │   ├── __init__.py
│   │   ├── connection.py
│   │   ├── consumer_runner.py
│   │   ├── exchanges.py
│   │   ├── idempotency.py
│   │   ├── publisher.py
│   │   ├── schemas.py
│   │   ├── setup.py
│   │   └── consumers/
│   │       ├── __init__.py
│   │       ├── base.py
│   │       ├── dlq_inspector.py
│   │       ├── task_analytics.py
│   │       ├── task_audit.py
│   │       └── task_notifications.py
│   ├── middleware/
│   │   ├── __init__.py
│   │   ├── rate_limit.py
│   │   └── request_id.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   └── workspace.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   └── workspace.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   └── workspace.py
│   ├── workers/
│   │   ├── analytics_tasks.py
│   │   ├── cleanup_tasks.py
│   │   └── email_tasks.py
│   └── ws/
│       ├── auth.py
│       ├── manager.py
│       └── router.py
├── backend/
│   └── app/
│       └── middleware/
│           └── __init__.py
└── loadtest/
    ├── ratelimit_test.js
    └── workspace_bench.js
```

## Frontend
```text
frontend/
├── eslint.config.js
├── index.html
├── package.json
├── package-lock.json
├── README.md
├── tsconfig.app.json
├── tsconfig.json
├── tsconfig.node.json
├── vite.config.ts
├── public/
│   ├── favicon.svg
│   └── icons.svg
└── src/
    ├── App.css
    ├── App.tsx
    ├── index.css
    ├── main.tsx
    └── assets/
        ├── hero.png
        ├── react.svg
        └── vite.svg
```

## Infrastructure
```text
infra/
├── docker/
├── k8s/
└── nginx/
```

## Notes
- The backend contains authentication, workspace APIs, database migrations, middleware, WebSocket support, Celery workers, Redis integration, and RabbitMQ event consumers.
- The frontend is a Vite + React + TypeScript application.
- Infrastructure folders are prepared for Docker, Kubernetes, and Nginx deployment configuration.
- Generated directories and runtime artifacts such as virtual environments, dependencies, Python caches, build output, and local database or Celery files are excluded from this overview.
