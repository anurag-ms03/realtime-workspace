# Realtime Workspace — Complete Project Documentation

> Documentation version: 1.0  
> Last updated: 2026-10-29

## 1. Executive Summary

Realtime Workspace is a full-stack, backend-first collaboration platform intended for managing users, workspaces, projects, tasks, audit information, analytics, notifications, and realtime presence updates. The implemented backend uses FastAPI, PostgreSQL, Redis, RabbitMQ, Celery, WebSockets, and SQLAlchemy. The frontend is a React 19 and TypeScript application created with Vite, but its current UI is still the standard starter application and is not yet integrated with the backend.

The project has three primary architectural themes:

1. A synchronous REST application for authentication and domain operations.
2. An asynchronous event pipeline for task notifications, auditing, and analytics.
3. Scheduled and background work for verification emails, cleanup, and analytics rollups.

## 2. Product Scope

### 2.1 Implemented Capabilities

- User registration and login
- Access and refresh JWT tokens
- Token logout using a Redis-backed blacklist
- Email verification and password reset flows using Redis tokens
- Workspace creation, listing, retrieval, update, and soft deletion
- Workspace member invitation and role-based access
- Project creation, listing, retrieval, update, archive filtering, and deletion
- Task creation, listing, filtering, retrieval, update, completion, and deletion
- Task status, priority, assignee, position, and due-date handling
- Audit-log creation for domain mutations
- Redis caching for workspace and project data
- Redis rate limiting per IP or authenticated user
- RabbitMQ event publishing and consumer processing
- Realtime WebSocket presence and workspace broadcasts
- Retry, dead-letter, and event-idempotency mechanisms
- Celery worker and beat scheduling
- PostgreSQL, Redis, and RabbitMQ local infrastructure

### 2.2 Current Frontend Status

The frontend is initialized with React 19, TypeScript, Vite 8, and ESLint. At present, `frontend/src/App.tsx` contains the default Vite starter interface rather than workspace-specific screens. Backend integration, routing, state management, authentication screens, and realtime UI updates remain to be implemented.

### 2.3 Not Yet Production Complete

- No polished user interface
- No frontend REST or WebSocket integration
- Email delivery is currently simulated through logging
- Redis analytics exists, but no public analytics dashboard API is implemented
- Audit consumers write logs in some synchronous paths and log event data, rather than providing a complete event-audit pipeline
- In-memory WebSocket state is process-local
- Infrastructure deployment folders have been prepared but contain no complete Kubernetes or Nginx implementation in the workspace
- Automated backend test suites are not present
- Secrets and environment configuration need production hardening
- File uploads, comments, attachments, and rich notifications are not implemented

## 3. Technology Stack

| Area | Technology |
|---|---|
| Backend framework | FastAPI 0.136.1 |
| ASGI server | Uvicorn 0.47.0 |
| Language | Python 3.x |
| ORM | SQLAlchemy 2.0 |
| Database migrations | Alembic 1.18 |
| Validation | Pydantic 2.13 and Pydantic Settings |
| Authentication | python-jose, JWT, Passlib, bcrypt |
| Database | PostgreSQL 15 |
| Cache and transient state | Redis 7 |
| Message broker | RabbitMQ 3.12 |
| Async RabbitMQ client | aio-pika 9.4 |
| Background jobs | Celery 5.6, Kombu, AMQP |
| Scheduled jobs | Celery Beat |
| WebSocket support | FastAPI/Starlette and websockets |
| Frontend framework | React 19.2 |
| Frontend language | TypeScript 6 |
| Frontend build tool | Vite 8 |
| Frontend linting | ESLint 10 |
| Container infrastructure | Docker Compose |
| Load testing | k6 scripts |

## 4. Repository Layout

```text
realtime-workspace/
├── docker-compose.yml
├── PROJECT_CONTEXT.md
├── PROJECT_DOCUMENTATION.md
├── PROJECT_FILE_STRUCTURE.md
├── README.md
├── backend/
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── alembic/
│   ├── loadtest/
│   │   ├── ratelimit_test.js
│   │   └── workspace_bench.js
│   └── app/
│       ├── api/v1/       REST routes and router registration
│       ├── core/         Configuration, security, Redis, Celery, rate limits
│       ├── db/           SQLAlchemy engine and session management
│       ├── events/       RabbitMQ topology, publisher, consumers, retries
│       ├── middleware/   HTTP middleware
│       ├── models/       SQLAlchemy database models
│       ├── schemas/      Pydantic request and response models
│       ├── services/     Domain and business logic
│       ├── workers/      Celery tasks
│       └── ws/           WebSocket authentication and connection manager
├── frontend/
│   └── src/
│       ├── App.tsx
│       ├── main.tsx
│       ├── App.css
│       └── assets/
└── infra/
    ├── docker/
    ├── k8s/
    └── nginx/
```

## 5. High-Level Architecture

```mermaid
flowchart LR
    U[Browser / API Client]

    subgraph CLIENT[Frontend]
        R[React + TypeScript + Vite]
    end

    subgraph API_APP[FastAPI Application]
        MW[CORS + Redis Rate Limiting]
        REST[REST API /api/v1]
        AUTH[JWT Authentication]
        DOM[Workspace, Project, Task Services]
        WSA[WebSocket /ws]
    end

    subgraph STORES[Data and State]
        PG[(PostgreSQL)]
        REDIS[(Redis)]
    end

    subgraph BROKER[RabbitMQ]
        TX[task.events Topic Exchange]
        NQ[Notifications Queue]
        AQ[Audit Queue]
        ANQ[Analytics Queue]
        RX[Retry Exchange + Delay Queues]
        DLX[Dead-Letter Exchange + Queues]
    end

    subgraph WORKERS[Background Processing]
        NC[Notification Consumer]
        AC[Audit Consumer]
        ANC[Analytics Consumer]
        CW[Celery Worker]
        CB[Celery Beat]
    end

    U -->|HTTP and WebSocket| R
    R -->|JSON / Bearer JWT| MW
    R <-->|JWT WebSocket connection| WSA
    MW --> REST
    REST --> AUTH
    REST --> DOM

    DOM --> PG
    AUTH --> PG
    AUTH --> REDIS
    MW --> REDIS

    DOM -->|Task events| TX
    TX --> NQ
    TX --> AQ
    TX --> ANQ

    NQ --> NC
    AQ --> AC
    ANQ --> ANC

    NC -->|Broadcast| WSA
    ANC --> REDIS
    AC -->|Event log / audit trail| PG
    NC --> RX
    AC --> RX
    ANC --> RX
    RX --> TX
    NC --> DLX
    AC --> DLX
    ANC --> DLX

    CB -->|Scheduled tasks| CW
    DOM -->|Celery email tasks| CW
    CW --> REDIS
    CW --> PG
```

## 6. Infrastructure Components

### 6.1 Docker Compose Services

#### PostgreSQL

- Image: `postgres:15-alpine`
- Database: `realtimeworkspace`
- User: `rwuser`
- Host port: `5432`
- Data volume: `postgres_data`
- Health check: `pg_isready`

#### Redis

- Image: `redis:7-alpine`
- Host port: `6379`
- Data volume: `redis_data`
- Used for cache, verification/reset tokens, JWT blacklist, rate limiting, analytics counters, and Celery results

#### RabbitMQ

- Image: `rabbitmq:3.12-management-alpine`
- AMQP port: `5672`
- Management interface port: `15672`
- Default credentials are configured in Docker Compose for local development
- Data volume: `rabbitmq_data`

### 6.2 Local Startup

From the repository root:

```powershell
docker compose up -d
```

Run the backend:

```powershell
cd backend
uvicorn app.main:app --reload
```

Run Celery Beat:

```powershell
cd backend
celery -A app.core.celery_app beat --loglevel=info
```

Run a Celery worker:

```powershell
cd backend
celery -A app.core.celery_app worker --loglevel=info --pool=solo
```

Run the frontend:

```powershell
cd frontend
npm install
npm run dev
```

The API documentation is exposed by FastAPI at `/api/docs`, with ReDoc at `/api/redoc`.

## 7. Configuration

Configuration is loaded by Pydantic Settings from `backend/.env`.

Required values:

```text
APP_NAME
ENVIRONMENT
DEBUG
SECRET_KEY
DATABASE_URL
REDIS_URL
RABBITMQ_URL
CELERY_BROKER_URL
CELERY_RESULT_BACKEND
```

Default behavior:

- Celery broker defaults to `RABBITMQ_URL`.
- Celery result backend defaults to `REDIS_URL`.
- CORS allows `http://localhost:3000` and `http://localhost:5173`.

Example local values are conceptually:

```text
DATABASE_URL=postgresql://rwuser:rwpassword@localhost:5432/realtimeworkspace
REDIS_URL=redis://localhost:6379/0
RABBITMQ_URL=amqp://rwuser:rwpassword@localhost:5672/
```

The `.env` file must not be committed or shared because it contains credentials and JWT secrets.

## 8. Backend Application Structure

### 8.1 Startup

The FastAPI startup procedure:

1. Opens a PostgreSQL connection and verifies it with `SELECT 1`.
2. Pings Redis.
3. Connects the RabbitMQ manager.
4. Declares RabbitMQ exchanges and queues.
5. Starts task consumers and DLQ inspectors.

Shutdown stops consumers and disconnects RabbitMQ.

### 8.2 Middleware

The application registers:

- Redis-backed rate limiting
- CORS handling

The comments indicate middleware ordering intentionally places the rate limiter outside or inside related middleware so limited browser responses can retain CORS headers.

### 8.3 Health Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /health` | Verifies application status and reports RabbitMQ connection state |
| `GET /health/celery` | Checks Celery worker activity and RabbitMQ Celery queue depth |
| `/api/docs` | Swagger UI |
| `/api/redoc` | ReDoc |

## 9. Authentication and Authorization

### 9.1 Password Security

Passwords are hashed using Passlib with bcrypt. Plain-text passwords are never stored.

### 9.2 JWT Tokens

Access tokens:

- HS256 signed JWT
- 30-minute lifetime by default
- Include subject, token type, expiration, and unique JTI

Refresh tokens:

- HS256 signed JWT
- Seven-day lifetime by default
- Can only be used by the refresh-token endpoint

### 9.3 Logout and Blacklist

On logout, the access token's JTI is stored in Redis for the remaining token lifetime. Token blacklisting is checked by authentication dependencies.

### 9.4 Email Verification

Email verification uses a Redis-backed opaque token:

- Verification token prefix is stored in Redis.
- Tokens expire after a configurable period.
- Successful verification marks the user record as verified.

### 9.5 Password Reset

Password reset is intentionally non-enumerating: the API returns the same generic response whether or not the email exists. If the account exists, the reset link is sent through the email Celery task.

## 10. REST API

All REST endpoints are mounted under `/api/v1`.

### 10.1 Authentication Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Register a user |
| POST | `/auth/login` | Obtain access and refresh tokens |
| POST | `/auth/refresh` | Refresh access token |
| POST | `/auth/logout` | Blacklist the current access token |
| POST | `/auth/resend-verification` | Queue verification email |
| POST | `/auth/verify-email` | Verify email with Redis token |
| POST | `/auth/forgot-password` | Request password reset |
| POST | `/auth/reset-password` | Set a new password |
| GET | `/auth/me` | Return authenticated user |

### 10.2 Workspace Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/workspaces` | Create workspace |
| GET | `/workspaces?page=1&page_size=20` | List current user's workspaces |
| GET | `/workspaces/{slug}` | Retrieve workspace and members by slug |
| PATCH | `/workspaces/{workspace_id}` | Update workspace |
| DELETE | `/workspaces/{workspace_id}` | Soft-delete workspace |
| POST | `/workspaces/{workspace_id}/members` | Invite or add an existing user |

### 10.3 Project Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/workspaces/{workspace_id}/projects` | Create project |
| GET | `/workspaces/{workspace_id}/projects` | List projects with pagination and archive filtering |
| GET | `/workspaces/{workspace_id}/projects/{project_id}` | Retrieve project |
| PATCH | `/workspaces/{workspace_id}/projects/{project_id}` | Update project |
| DELETE | `/workspaces/{workspace_id}/projects/{project_id}` | Delete project |

### 10.4 Task Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/workspaces/{workspace_id}/projects/{project_id}/tasks` | Create task and publish event |
| GET | `/workspaces/{workspace_id}/projects/{project_id}/tasks` | List filtered, paginated tasks |
| GET | `/workspaces/{workspace_id}/projects/{project_id}/tasks/{task_id}` | Retrieve task |
| PATCH | `/workspaces/{workspace_id}/projects/{project_id}/tasks/{task_id}` | Update task and publish events |
| DELETE | `/workspaces/{workspace_id}/projects/{project_id}/tasks/{task_id}` | Delete task |

Supported task filters include status and assignee ID. Pagination supports up to 200 tasks per page for task lists and 100 records per page for workspaces and projects.

## 11. Data Model

```mermaid
erDiagram
    USER ||--o{ WORKSPACE_MEMBER : has
    WORKSPACE ||--o{ WORKSPACE_MEMBER : includes
    WORKSPACE ||--o{ PROJECT : contains
    PROJECT ||--o{ TASK : contains
    USER ||--o{ PROJECT : created_by
    USER ||--o{ TASK : created_by
    USER ||--o{ TASK : assignee
    USER ||--o{ AUDIT_LOG : actor

    USER {
        uuid id PK
        string email UK
        string username UK
        string hashed_password
        string full_name
        enum role
        bool is_active
        bool is_verified
        datetime created_at
        datetime updated_at
    }

    WORKSPACE {
        uuid id PK
        string name
        string slug UK
        text description
        bool is_active
        datetime created_at
        datetime updated_at
    }

    WORKSPACE_MEMBER {
        uuid id PK
        uuid workspace_id FK
        uuid user_id FK
        enum role
        datetime joined_at
    }

    PROJECT {
        uuid id PK
        uuid workspace_id FK
        uuid created_by FK
        string name
        text description
        bool is_archived
        datetime created_at
        datetime updated_at
    }

    TASK {
        uuid id PK
        uuid project_id FK
        uuid assignee_id FK
        uuid created_by FK
        string title
        text description
        enum status
        enum priority
        int position
        datetime due_date
        datetime completed_at
        datetime created_at
        datetime updated_at
    }

    AUDIT_LOG {
        uuid id PK
        uuid user_id FK
        string entity_type
        uuid entity_id
        string action
        text changes
        string ip_address
        datetime created_at
    }
```

### 11.1 User Roles

User-level roles:

- `admin`
- `member`
- `viewer`

Workspace membership roles:

- `owner`
- `admin`
- `member`

### 11.2 Workspace Authorization

- Workspace members can read and create items based on the implemented membership checks.
- Workspace updates require owner or admin membership.
- Project and member updates require owner or admin membership.
- Workspace deletion requires owner membership.
- Member invitations require owner or admin membership.

These checks operate from database membership rather than trusting frontend state.

### 11.3 Task Values

Statuses:

- `todo`
- `in_progress`
- `in_review`
- `done`
- `cancelled`

Priorities:

- `low`
- `medium`
- `high`
- `urgent`

## 12. Caching and Redis Usage

| Redis Function | Key Pattern | Purpose |
|---|---|---|
| Rate limiting | IP/user-based key | Sliding-window request caps |
| JWT blacklist | `blacklist:<jti>` | Logout token invalidation |
| Email verification | verification prefix | One-time user verification token |
| Password reset | reset prefix | One-time reset token |
| Workspace cache | `workspace:slug:<slug>` | Cache workspace details |
| Project cache | `projects:<workspace_id>:*` | Cache project lists |
| Analytics counters | `analytics:<workspace_id>:counters` | Live task event counters |
| Analytics snapshots | `analytics:<workspace_id>:snapshots` | Historical rolled-up snapshots |
| Cache helper | `rwcache:*` | Serialized application values |

Workspace list responses are not currently cached. Cache reads are always followed by a live membership check where authorization is important, avoiding cache-based authorization bypass.

## 13. Rate Limiting

Authentication endpoints are limited by IP to 10 requests per minute per path.

General traffic is limited by:

- User ID extracted from a bearer token when available
- Otherwise client IP address
- Default limit: 300 requests per 60-second window

Exempt paths include API documentation and `/health` endpoints. The WebSocket path is also exempt from the HTTP middleware limiter.

When exceeded, the API returns HTTP 429 with:

```text
Retry-After: 60
X-RateLimit-Limit: <limit>
X-RateLimit-Remaining: 0
```

## 14. RabbitMQ Event Architecture

### 14.1 Task Domain Events

| Event | Trigger | Routing Key |
|---|---|---|
| Task created | A task is committed and published | `task.created` |
| Task updated | A task mutation is committed and published | `task.updated` |
| Task completed | Update changes status to `done` for the first time | `task.completed` |

Each event has:

- A unique event ID for idempotency
- An event type
- An occurrence timestamp
- A typed payload
- Persistent delivery mode

### 14.2 Exchange and Queue Topology

```mermaid
flowchart LR
    P[Task Service Publisher]
    TE[task.events / topic]

    NQ[task.notifications.queue]
    AQ[task.audit.queue]
    ANQ[task.analytics.queue]

    NC[Notification Consumer]
    AC[Audit Consumer]
    ANC[Analytics Consumer]

    RE[retry / direct]
    DLQ[Dead-Letter Exchange / direct]
    DLQN[Notification DLQ]
    DLQA[Audit DLQ]
    DLQAN[Analytics DLQ]

    P -->|Persistent JSON| TE
    TE -->|task.*| NQ
    TE -->|task.*| AQ
    TE -->|task.*| ANQ

    NQ --> NC
    AQ --> AC
    ANQ --> ANC

    NC -->|failure| RE
    AC -->|failure| RE
    ANC -->|failure| RE

    NC -->|max retries| DLQ
    AC -->|max retries| DLQ
    ANC -->|max retries| DLQ
    DLQ --> DLQN
    DLQ --> DLQA
    DLQ --> DLQAN
```

### 14.3 Consumers

#### Notification Consumer

- Logs task notification information
- Broadcasts task events to workspace WebSocket subscribers
- Supports a simulated failure if the task title is `FAIL_TEST`

#### Audit Consumer

- Logs structured task event details
- Intended as the basis for persistent or external audit processing

#### Analytics Consumer

- Maintains live task counters by workspace in Redis
- Tracks created, updated, and completed events

#### DLQ Inspectors

The application starts dedicated inspectors for notification, audit, and analytics dead-letter queues. Inspector behavior should be reviewed through the implementation and management UI before production use.

### 14.4 Reliability Behavior

- Main queues bind with a one-day message TTL.
- Main queues declare a dead-letter exchange.
- Event processing checks a Redis idempotency key based on event ID and queue name.
- Duplicate deliveries are acknowledged and skipped.
- Transient failures schedule up to three retries.
- Retry delays are implementation-defined: 2 seconds, 4 seconds, and 8 seconds.
- A delay queue TTL routes the message back to its original queue.
- After the retry limit is reached, the message moves to the dead-letter exchange.

## 15. Celery Background Processing

### 15.1 Worker Configuration

Celery uses:

- RabbitMQ as the default broker when `CELERY_BROKER_URL` is not separately configured
- Redis as the default result backend when `CELERY_RESULT_BACKEND` is not separately configured
- JSON serialization
- UTC scheduling

### 15.2 Celery Tasks

#### Email Tasks

- Verification email task
- Password reset email task

Both are simulated in the current implementation by logging delivery links. Production implementations should integrate SMTP or an email provider.

#### Cleanup Task

`purge_expired_soft_deleted_workspaces`:

- Runs daily at 3:00 UTC through Celery Beat
- Finds workspaces inactive for more than 30 days
- Creates an audit log before purging
- Hard-deletes the workspace
- Uses cascade behavior for projects and tasks

#### Analytics Rollup Task

`rollup_task_analytics`:

- Runs every 15 minutes through Celery Beat
- Scans Redis analytics counter keys
- Writes timestamped snapshots into per-workspace history lists
- Does not reset live counters, so snapshots represent cumulative counts

## 16. WebSocket Real-Time Architecture

### 16.1 Endpoint

`WS /ws?token=<access-token>`

Connection behavior:

1. FastAPI accepts the WebSocket connection.
2. The JWT access token is decoded and verified.
3. The user is loaded from PostgreSQL.
4. The user's workspace memberships are loaded.
5. The connection is stored under the user's ID.
6. The user is subscribed to each membership workspace.
7. Presence events are broadcast for online and offline transitions.

### 16.2 Connection Model

The WebSocket manager is process-local and maintains:

- User ID to active WebSocket connection sets
- Workspace ID to subscribed user ID sets

A user can have multiple tabs or devices. A workspace member is marked offline only when the user's final connection disappears.

### 16.3 Realtime Messages

The notification consumer forwards task payloads as:

```json
{
  "type": "task.created",
  "payload": {}
}
```

Presence events use:

```json
{
  "type": "presence.online",
  "payload": { "user_id": "..." }
}
```

or:

```json
{
  "type": "presence.offline",
  "payload": { "user_id": "..." }
}
```

### 16.4 Scaling Limitation

An in-memory connection registry cannot coordinate WebSockets across multiple application instances. A scaled deployment requires Redis Pub/Sub, Redis Streams, RabbitMQ WebSocket fan-out, a dedicated realtime gateway, or another shared connection-routing mechanism.

## 17. Database Migration Strategy

Alembic manages schema migrations under `backend/alembic/versions`.

Typical operations:

```powershell
cd backend
alembic upgrade head
alembic revision --autogenerate -m "describe change"
```

The migration set includes user, workspace, project, task, membership, and audit-related schema creation or indexing updates.

## 18. Load Testing

### 18.1 Rate-Limit Test

`backend/loadtest/ratelimit_test.js` sends 15 login requests from one virtual user and logs status plus remaining rate-limit tokens.

Run with k6:

```powershell
cd backend
k6 run loadtest/ratelimit_test.js
```

### 18.2 Workspace Benchmark

`backend/loadtest/workspace_bench.js`:

- Logs in once in the setup function
- Shares the access token with 10 virtual users
- Runs for 30 seconds
- Exercises workspace detail and project list endpoints
- Includes a short sleep between iterations

Run with k6:

```powershell
cd backend
k6 run loadtest/workspace_bench.js
```

## 19. Security Considerations

### Implemented

- Password hashing
- JWT expiration
- Refresh-token type validation
- Redis logout blacklist
- Redis-backed verification/reset secrets
- Workspace membership checks
- Workspace role checks
- Redis rate limiting
- Password reset user-enumeration protection
- CORS allow-list for local origins

### Recommended Before Production

- Move all secrets to a secret manager or protected environment.
- Replace the development JWT secret with a high-entropy unique secret.
- Add issuer and audience claims to JWTs.
- Rotate refresh tokens and support refresh-token revocation families.
- Implement real SMTP/provider email delivery.
- Add brute-force protections and account lockout policies if appropriate.
- Add security headers and HTTPS termination.
- Protect management interfaces and broker credentials.
- Remove development credentials from Docker defaults.
- Configure database TLS and broker TLS.
- Add request IDs and structured audit/security logging.
- Introduce strict workspace-level permission policy tests.
- Review exception handling for information disclosure.
- Ensure backup and secret recovery procedures.

## 20. Data Consistency and Failure Semantics

### 20.1 REST Transaction Boundaries

Domain mutations generally commit through SQLAlchemy before publishing asynchronous task events. This makes database state durable before event publication, but the code does not implement a transactional outbox.

Consequences:

- A database commit can succeed while the RabbitMQ publish fails.
- A publish can succeed while downstream processing fails or is delayed.
- Retry/idempotency handling protects RabbitMQ consumers, but does not guarantee database-event atomicity.

A production implementation should add an outbox table and worker to atomically record and publish domain events.

### 20.2 Audit Logging

Workspace, project, task, and membership mutations create `AuditLog` rows in the synchronous service where implemented. RabbitMQ task audit processing currently logs event details; the consumer does not independently write a dedicated task event row.

### 20.3 Soft Deletion

Workspace deletion sets `is_active=False` and updates the modification timestamp. The workspace remains in PostgreSQL until the daily cleanup task reaches its 30-day grace period, then it is hard-deleted.

## 21. Operational Runbook

### 21.1 Start the Stack

```powershell
docker compose up -d
```

Verify PostgreSQL, Redis, and RabbitMQ containers are healthy:

```powershell
docker compose ps
```

### 21.2 Start the API

```powershell
cd backend
uvicorn app.main:app --reload
```

### 21.3 Start Background Work

```powershell
cd backend
celery -A app.core.celery_app worker --loglevel=info --pool=solo
celery -A app.core.celery_app beat --loglevel=info
```

### 21.4 Start Frontend Development

```powershell
cd frontend
npm install
npm run dev
```

### 21.5 Management UI

RabbitMQ management interface:

```text
http://localhost:15672
```

### 21.6 Troubleshooting

#### API starts but RabbitMQ fails

- Verify RabbitMQ is healthy on port `5672`.
- Verify credentials in `.env` match Docker Compose.
- Inspect RabbitMQ logs and management queues.

#### Redis connection failures

- Verify the Redis container is running.
- Confirm `REDIS_URL` uses the correct host and port.

#### PostgreSQL failures

- Verify migration state with Alembic.
- Check `DATABASE_URL` credentials and database name.

#### Celery jobs are not running

- Confirm both Beat and a worker process are running.
- Confirm Celery broker settings match RabbitMQ.
- Check the worker registration and task names.

#### WebSocket disconnects

- Confirm the token is an unexpired access JWT.
- Confirm the WebSocket client uses `/ws?token=<token>`.
- Verify the user has workspace memberships.

## 22. Test Strategy

### Current State

- Backend unit and integration tests are not present in the workspace structure.
- The project has two k6 load-test scripts.
- Health endpoints offer limited operational verification.

### Recommended Pyramid

1. Unit tests for JWTs, password hashes, Redis helpers, role checks, and schemas.
2. Service tests for workspace, project, task, and audit behavior.
3. API integration tests with PostgreSQL and Redis test containers.
4. RabbitMQ integration tests for event publishing, retries, idempotency, and dead-lettering.
5. WebSocket tests for authentication, presence, subscriptions, and disconnect cleanup.
6. Celery task tests for email, cleanup, and analytics jobs.
7. Frontend component and end-to-end tests after UI integration.
8. Load tests for login, workspace reads, task writes, and WebSocket fan-out.

## 23. Production Deployment Blueprint

A complete production deployment should separate or compose services at infrastructure boundaries:

```mermaid
flowchart TB
    DNS[DNS / CDN]
    LB[Load Balancer / Reverse Proxy]
    FE[Static React Frontend]
    API1[FastAPI Instance 1]
    API2[FastAPI Instance 2]
    RT[Realtime Gateway / Broker Fan-out]
    PG[(Managed PostgreSQL + Replica)]
    REDIS[(Managed Redis Cluster)]
    RMQ[(Managed RabbitMQ Cluster)]
    WORKERS[Celery Workers]
    BEAT[Single Celery Beat Instance]
    OBS[Metrics, Logs, Tracing]

    DNS --> FE
    DNS --> LB
    LB --> API1
    LB --> API2
    LB --> RT

    API1 --> PG
    API2 --> PG
    API1 --> REDIS
    API2 --> REDIS
    API1 --> RMQ
    API2 --> RMQ

    RT --> REDIS
    RMQ --> WORKERS
    RMQ --> RT
    BEAT --> RMQ

    API1 --> OBS
    API2 --> OBS
    RT --> OBS
    WORKERS --> OBS
```

Deployment requirements:

- Run only one Celery Beat scheduler to avoid duplicate schedules.
- Run multiple Celery workers for throughput.
- Scale FastAPI instances independently behind HTTPS.
- Replace process-local WebSocket state with shared realtime routing.
- Use PostgreSQL connection pools appropriate to instance count.
- Use Redis for shared cache and ephemeral state.
- Deploy RabbitMQ with persistence and durable queues.
- Configure liveness and readiness probes.
- Export logs and metrics to centralized monitoring.
- Add distributed tracing for REST requests and RabbitMQ messages.
- Run migrations as an explicit deployment step.

## 24. Development Roadmap

### Phase 1 — Frontend Product Integration

- Implement registration, login, logout, refresh, and recovery screens.
- Add route protection and persisted token handling.
- Build workspace, project, task, and member management screens.
- Add loading, error, empty, and optimistic-update states.
- Connect task WebSocket updates to UI state.

### Phase 2 — Reliability

- Add database integration and unit test suites.
- Implement an event outbox.
- Add a public analytics API.
- Improve cleanup and audit transactions.
- Replace simulated email delivery with a real provider.

### Phase 3 — Realtime Scale

- Introduce a shared realtime event bus.
- Add horizontal WebSocket gateway support.
- Improve reconnect and token-refresh behavior.
- Move subscriptions from membership snapshots into shared authorization state.

### Phase 4 — Operational Maturity

- Complete Docker, Kubernetes, and Nginx configuration.
- Add metrics, dashboards, alerts, backups, and tracing.
- Establish production secret management and certificate rotation.
- Add migrations, release, rollback, and incident procedures.

## 25. Architectural Strengths

- Modular separation of API, service, model, schema, middleware, event, worker, and WebSocket concerns
- Strong domain hierarchy for users, workspaces, projects, and tasks
- Durable RabbitMQ event processing with persistent messages
- Consumer idempotency, retries, delay queues, and dead-letter handling
- Redis-backed cache and operational data
- Role-based authorization at the service layer
- Celery scheduling for maintenance and rollups
- Health endpoints and load-testing scripts
- Docker Compose for repeatable local infrastructure

## 26. Key Technical Risks

- Frontend remains unintegrated with backend APIs.
- Email delivery is not implemented.
- WebSocket connection state is local to one FastAPI process.
- The event system lacks a transactional outbox.
- RabbitMQ consumer shutdown is minimal and may not drain connections cleanly.
- Task audit events are primarily logging rather than durable event storage.
- Analytics rollups do not reset counters and history may grow without retention.
- Rate-limit counters, cache, blacklist, and analytics share Redis without dedicated operational policies.
- No automated test suite is present.
- Deployment folders are prepared but incomplete.
- Default container credentials are inappropriate outside local development.

## 27. Conclusion

Realtime Workspace already contains a substantial backend foundation for a collaborative SaaS application. Its strongest completed areas are domain modeling, REST APIs, JWT authentication, Redis-backed operational features, RabbitMQ task events, retry/DLQ handling, WebSockets, and Celery scheduling.

The most important next step is completing the React client and connecting it to the established API. After frontend integration, the project should prioritize transactional event publishing, shared realtime scaling, durable audit storage, real email delivery, automated testing, and production deployment infrastructure.

Logs answer "what happened to this request?", metrics answer "how is the system behaving?" and Sentry answers "what broke, and where?". The request_id ties all three together.
Found through metrics: the retry/duplicate counters showed that failed events were being silently dropped. The logs looked normal, and it was the counters that exposed the bug. The fix was to release the idempotency claim on failure.
Known limitation: the claim-first idempotency pattern can lose an event if the process crashes between claiming it and acknowledging it.
Gotcha: RequestIDMiddleware has to be the last add_middleware call in main.py, as the outermost layer. Otherwise nothing carries a request_id.