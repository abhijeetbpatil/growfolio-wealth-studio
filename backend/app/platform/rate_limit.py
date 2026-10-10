from app.core.redis import redis
from app.shared.errors import TooManyRequests


async def hit(key: str, *, limit: int, window_seconds: int) -> None:
    """Fixed-window counter in Redis. Raises TooManyRequests once `limit` is exceeded within the window."""
    # ponytail: fixed window allows up to 2x burst at window edges; switch to sliding log if that matters.
    full_key = f"rl:{key}"
    count = await redis.incr(full_key)
    if count == 1:
        await redis.expire(full_key, window_seconds)
    if count > limit:
        raise TooManyRequests("Too many attempts. Try again later.")


async def reset(key: str) -> None:
    await redis.delete(f"rl:{key}")
