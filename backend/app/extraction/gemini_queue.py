from collections.abc import Iterator
from contextlib import contextmanager, suppress

from redis import Redis
from redis.exceptions import RedisError

from app.extraction.providers import GeminiFailure


@contextmanager
def provider_slot(url: str, limit: int) -> Iterator[None]:
    """Hold one shared provider slot, with expiry if a worker disappears."""
    client = Redis.from_url(url, socket_timeout=2, socket_connect_timeout=2)
    try:
        for index in range(limit):
            lock = client.lock(f"documind:gemini:slot:{index}", timeout=65)
            try:
                acquired = lock.acquire(blocking=False)
            except RedisError:
                raise GeminiFailure("provider_unavailable") from None
            if acquired:
                try:
                    yield
                finally:
                    with suppress(RedisError):
                        lock.release()
                return
        raise GeminiFailure("provider_capacity")
    finally:
        client.close()
