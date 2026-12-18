from prometheus_client import Counter, Gauge, disable_created_metrics

disable_created_metrics()   # drops the unused *_created timestamp series

EVENTS_PUBLISHED = Counter(
    "rw_events_published_total",
    "Events published to RabbitMQ",
    ["event_type"],
)

EVENTS_CONSUMED = Counter(
    "rw_events_consumed_total",
    "Events handled by consumers",
    ["queue", "event_type", "outcome"],   # outcome: ack | duplicate | retry | dlq
)

CACHE_REQUESTS = Counter(
    "rw_cache_requests_total",
    "Cache lookups by result",
    ["result"],                            # hit | miss
)

WS_CONNECTIONS = Gauge(
    "rw_ws_connections",
    "Open WebSocket connections",
)

WS_CONNECTED_USERS = Gauge(
    "rw_ws_connected_users",
    "Distinct users with at least one open WebSocket",
)

for _queue in ("task.notifications", "task.audit", "task.analytics"):
    for _event in ("task.created", "task.updated", "task.completed"):
        for _outcome in ("ack", "duplicate", "retry", "dlq"):
            EVENTS_CONSUMED.labels(_queue, _event, _outcome)

for _event in ("task.created", "task.updated", "task.completed"):
    EVENTS_PUBLISHED.labels(_event)

for _result in ("hit", "miss"):
    CACHE_REQUESTS.labels(_result)