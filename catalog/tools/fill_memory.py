"""Writes 8000 values of 1000 letters into Redis (about 8 MB), for the demo of a full memory.    python -m tools.fill_memory"""
import redis
from redis.exceptions import ResponseError

client = redis.Redis()
saved = refused = 0
for n in range(1, 8001):
    try:
        client.set(f"item:{n}", "x" * 1000)
        saved += 1
    except ResponseError as error:  # Redis says no, because its memory is full
        refused, reason = refused + 1, error
print(f"Saved: {saved}. Refused: {refused}. Keys in Redis now: {client.dbsize()}")
if refused:
    print(f"Redis said: {reason}")
