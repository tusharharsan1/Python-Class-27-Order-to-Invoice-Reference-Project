# ShopNest catalog: Redis, caching and rate limiting

The catalog service of ShopNest at the end of the Redis class. FastAPI, async SQLAlchemy, MySQL 8, Redis 8 and Python 3.14.

- The product page comes from Redis. MySQL is asked only when Redis has nothing.
- When a product changes, its key is deleted. Every key has a life of ten minutes plus a few random seconds.
- If Redis is down or slow, the shop still works, only slower.
- The homework is finished here too: the numbers of a search sentence are kept for a day, with a lock for each sentence, and each caller can search by meaning five times a minute.

## What this class added

| File | What it does | How it is made |
|---|---|---|
| `app/core/config.py`, `app/main.py` | The address of Redis, a wait of 200 milliseconds, one client for the whole app, and the word `redis` in `/health` | Part 8 |
| `app/services/product_cache.py` | All the talk with Redis about products | Part 9 and Part 11 |
| `app/services/product_service.py` | Ask the cache first, then MySQL. Delete the key after a change | Part 9 |
| `app/routers/products.py` | `PATCH /api/v1/products/{id}` (admin only), and the service gets the cache | Starter and Part 9 |
| `tools/reads.py` | Reads a product many times and asks MySQL how many SELECTs it ran | Starter |
| `tools/fill_keys.py`, `tools/fill_memory.py` | The demos of a slow command and of a full memory | Starter |
| `app/services/query_vector_store.py`, `app/services/meaning_search.py` | The numbers of a sentence in Redis, with a lock | Homework |
| `app/services/rate_limiter.py`, `app/core/errors.py`, `app/core/handlers.py`, `app/routers/search.py` | Five searches a minute for each caller, then 429 with `Retry-After` | Homework |

The folder `given/` has the files of the class. Start with `given/README.md`.

## Run it

```bash
pip install -r requirements-dev.txt
cp .env.example .env                       # then write your own database password in it
alembic upgrade head
python -m scripts.load_products            # 194 products, only the first time
uvicorn app.main:app --reload              # port 8000. Needs MySQL, and Redis on port 6379
```

The search by meaning needs a free Gemini key and the numbers of all products (`python -m scripts.embed_products`, about 70 seconds, once). The user service runs on port 8001 and gives the login tokens.

## Test it

```bash
pytest -q                 # 135 tests. Needs MySQL, but no Redis: the tests use a Redis that runs inside Python
pytest -q -m "not db"     # no MySQL needed
```

## The numbers that we measured

On one laptop (Apple M4, Python 3.14, Redis 8.10, MySQL 8.4, redis-py 8.2.0):

- 100 reads of one product: 200 SELECTs without the cache, 2 with it, 0 when the key is already there.
- 20 reads at the same moment with an empty Redis: 40 SELECTs.
- `KEYS *` with 1.5 million keys: 123 to 131 milliseconds. `GET` is about 200,000 a second, with an empty Redis and with 1.5 million keys.
- Redis is down: 500 before Part 11, and 200 after it. Redis hangs: 0.43 seconds with our 200 milliseconds, and 5.8 seconds with the 5 seconds of the library.
- `Redis(...)` of redis-py 8.2 tries again by itself, and a dead Redis then costs 3 to 5 seconds. `from_url(...)` does not, so we use `from_url`.
