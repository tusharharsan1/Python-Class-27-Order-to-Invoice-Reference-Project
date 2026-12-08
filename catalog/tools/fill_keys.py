"""Puts many small keys in Redis, for the demo of a slow command.    python -m tools.fill_keys 1500000

The keys are called bulk:1, bulk:2 and so on. Remove them with redis-cli flushall, only on your own laptop.
"""
import sys

import redis

total = int(sys.argv[1])
client = redis.Redis()
for start in range(1, total + 1, 10_000):  # 10,000 keys in one command, so it takes seconds and not minutes
    client.mset({f"bulk:{n}": "x" for n in range(start, min(start + 10_000, total + 1))})
print(f"{total} keys written. Keys in Redis now: {client.dbsize()}")
