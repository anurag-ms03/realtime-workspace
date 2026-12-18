import json
import logging
from abc import ABC, abstractmethod
import aio_pika
from aio_pika.abc import AbstractIncomingMessage
import sentry_sdk
import structlog
from app.events import exchanges as ex
from app.events.idempotency import clear_event, is_duplicate
from app.core.metrics import EVENTS_CONSUMED

logger = logging.getLogger(__name__)


class BaseConsumer(ABC):
    MAX_RETRIES = 3
    queue_name: str = ""

    def __init__(self):
        self._channel = None
        self._queue = None

    async def start(self, channel: aio_pika.Channel) -> None:
        self._channel = channel
        self._queue = await channel.get_queue(self.queue_name)
        await self._queue.consume(self._on_message)
        logger.info(f"Consumer started → listening on queue: {self.queue_name}")

    async def _on_message(self, message: AbstractIncomingMessage) -> None:
        retry_count = int(message.headers.get("x-retry-count", 0))
        structlog.contextvars.clear_contextvars()

        try:
            body = json.loads(message.body.decode())
            event_type = body.get("event_type", "unknown")
            event_id = body.get("event_id", "unknown")

            structlog.contextvars.bind_contextvars(
                request_id=body.get("request_id"),
                event_id=event_id,
                event_type=event_type,
                queue=self.queue_name,
            )

            logger.info(
                f"[{self.queue_name}] Received event | "
                f"type={event_type} id={event_id} retry={retry_count}"
            )
            
             # ── Idempotency check ──────────────────────────────────────────
            if await is_duplicate(event_id, self.queue_name):
                EVENTS_CONSUMED.labels(self.queue_name, event_type, "duplicate").inc()   
                await message.ack()   # ack so it leaves the queue
                return                # skip processing entirely

            await self.handle_event(event_type, body)
            await message.ack()
            EVENTS_CONSUMED.labels(self.queue_name, event_type, "ack").inc()

            logger.info(
                f"[{self.queue_name}] ACK | type={event_type} id={event_id}"
            )

        except Exception as e:
            logger.error(
                f"[{self.queue_name}] Error processing message | "
                f"retry={retry_count} error={e}"
            )
            await self._handle_failure(message, retry_count, e)
    
    async def _handle_failure(
        self,
        message: AbstractIncomingMessage,
        retry_count: int,
        error: Exception,
     ) -> None:
        event_type = structlog.contextvars.get_contextvars().get("event_type", "unknown")
        event_id = structlog.contextvars.get_contextvars().get("event_id")
        if event_id:
            try:
                # The claim was taken before processing. The work didn't
                # complete, so release it, otherwise the retry is skipped.
                await clear_event(event_id, self.queue_name)
            except Exception as clear_err:
                logger.warning(
                    f"[{self.queue_name}] Could not release idempotency claim | "
                    f"error={clear_err}"
                )       
        next_retry = retry_count + 1

        if next_retry < self.MAX_RETRIES:
            delay_ms = ex.RETRY_DELAYS_MS[retry_count]  # 2s, 4s, 8s
            delay_queue = ex.retry_queue_name(self.queue_name, next_retry)

            # Publish to delay queue — it will TTL back to original queue
            retry_exchange = await self._channel.get_exchange(ex.RETRY_EXCHANGE)
            await retry_exchange.publish(
                aio_pika.Message(
                    body=message.body,
                    content_type="application/json",
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                    headers={
                        **dict(message.headers),
                        "x-retry-count": next_retry,
                        "x-last-error":  str(error),
                    },
                ),
                routing_key=delay_queue,
            )
            await message.ack()
            EVENTS_CONSUMED.labels(self.queue_name, event_type, "retry").inc()
            logger.warning(
                f"[{self.queue_name}] Retry {next_retry}/{self.MAX_RETRIES} "
                f"scheduled in {delay_ms}ms via {delay_queue}"
            )

        else:
            # Max retries exceeded → DLQ via nack
            await message.nack(requeue=False)
            EVENTS_CONSUMED.labels(self.queue_name, event_type, "dlq").inc()
            with sentry_sdk.new_scope() as scope:                     # ← ADD
                scope.set_tag("queue", self.queue_name)               # ← ADD
                scope.set_tag("event_type", event_type)               # ← ADD
                scope.set_tag("request_id", structlog.contextvars.get_contextvars().get("request_id"))
                scope.capture_exception(error) 
            logger.error(
                f"[{self.queue_name}] Max retries exceeded → sending to DLQ"
            )

    @abstractmethod
    async def handle_event(self, event_type: str, body: dict) -> None:
        ...