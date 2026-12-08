# ShopNest: from order to invoice, with Kafka and Redis

Four services of ShopNest at the end of the order class. Python 3.14, FastAPI, async SQLAlchemy, httpx, aiokafka 0.15, Kafka 4.4, MySQL 8, Redis 8 and Mailpit.

- The **catalog** takes an order. First it asks the user service for the customer's email (`GET /users/me` with her own token). Then, in one transaction, it locks the product row, takes the stock, saves a RESERVED order and writes the new stock into the Redis copy. The email is kept in the order row.
- The catalog **calls** the payment service for the payment link, because Asha cannot pay without it. If the payment service does not answer, the stock goes back at once.
- A **checker** in the catalog asks the payment service every 5 seconds through an internal door with a service key. PAID confirms the order. FAILED, EXPIRED, CANCELLED or a hold of 40 minutes that is over cancels the order and gives the stock back, only once.
- The **order row is the outbox.** A finished order has `sent_at` empty until a relay sends it to the Kafka topic `orders`. Kafka down loses nothing.
- The **notification service** reads `orders` and sends the invoice or the cancel email to the email in the event. The same event twice is still one email.

## What is in it

| Folder | What it is |
|---|---|
| `catalog/` | The catalog of the Redis class, plus the orders |
| `payment-service/` | The payment service, plus the internal door |
| `notification-service/` | The notification service of the Kafka class, plus the order emails |
| `user-auth-service/` | The user service of the Kafka class, not changed |
| `given/` | The files of the class. Start with `given/README.md` |
| `AGENTS.md` | The rules for a coding agent that works on orders |

| File that this class added or changed | What it does | Part |
|---|---|---|
| `catalog/app/db/models.py`, `migrations/versions/ec5343832cbd_orders.py` | The `orders` table, with `email`, `reserved_until` and `sent_at` | starter |
| `catalog/app/routers/orders.py` | `POST /orders` asks for the email, holds the stock and gets the link. `GET /orders/{id}` for the owner | 4, 6 |
| `catalog/app/services/order_jobs.py` | `finish`, the checker and the relay | 6, 8, 9 |
| `catalog/app/main.py` | Starts the checker and the relay with the catalog | 4, 8, 9 |
| `payment-service/app/core/security.py` | `from_our_service` checks `X-Service-Key` | 7 |
| `payment-service/app/routers/payments.py` | `GET /payments/internal/{id}` | 7 |
| `notification-service/app/events.py`, `app/main.py` | `OrderFinished` with the email, and the two order emails | 10 |

## Run it

You need Kafka on port 9092, Redis on 6379, Mailpit (SMTP on 1025, the inbox on http://localhost:8025) and MySQL. Make the topic once, with 3 partitions, before the catalog sends the first order:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --topic orders --partitions 3
```

Then start the user service on 8001 and the notification service as in the Kafka class, and:

```bash
# Stripe in test mode, as in the Stripe class: the webhooks come to this laptop
stripe listen --events checkout.session.completed,checkout.session.expired --forward-to localhost:8002/webhooks/stripe

# the payment service, on 8002. Paste your sk_test_ key: nothing shows, and it stays out of the history
cd payment-service
read -rs STRIPE_SECRET_KEY && export STRIPE_SECRET_KEY
export STRIPE_WEBHOOK_SECRET=$(stripe listen --print-secret) SERVICE_KEY=class-27-demo-key
uvicorn app.main:app --port 8002

# the catalog, on 8000
cd catalog
export SERVICE_KEY=class-27-demo-key
alembic upgrade head
uvicorn app.main:app
```

A real service key lives in a secret store, never in a file. The catalog asks for a Stripe link.

Pay on the Stripe page with the test card `4242 4242 4242 4242`, any future date and any CVC. To see an expired session at once: `curl -u "$STRIPE_SECRET_KEY:" -X POST https://api.stripe.com/v1/checkout/sessions/<cs_test_...>/expire`.

## Test it

```bash
cd catalog && pytest -q                 # 142 tests. Needs MySQL, no Kafka, no user or payment service
cd payment-service && pytest -q         # 168 tests
cd notification-service && pytest -q    # 8 tests. Needs nothing
```

## The numbers that we measured

On one laptop (Apple M4, Python 3.14, Kafka 4.4.0 with one broker), on 8 December 2026. The payment steps used the pretend gateways of the payment classes (`payment-service/tools/`), which follow the real APIs, so with real Stripe the payment itself adds about a second:

- `POST /orders` with the payment link: 201 in 0.044 to 0.103 seconds. The stock 10 became 8 on the page and in the Redis copy.
- Two buyers of the last 2 cables at the same moment: one 201, one 409 "Only 0 left of USB-C Cable". The stock never went below 0.
- Payment service stopped: 503 in 0.011 seconds, and the stock came back.
- Real Stripe in test mode (rupees accepted), with the email asked from the user service: `POST /orders` 201 in 0.63 to 0.78 seconds. Paid with 4242: the invoice came about 5 seconds after `stripe listen` showed the webhook. Expired with Stripe's `/expire`: the cancel email came 3.5 seconds after the call, and the stock came back. All three emails (welcome, invoice, cancel) went to the address that the user service gave.
- Paid: the invoice was in Mailpit 3.74 to 4.04 seconds after the webhook (the checker asks every 5 seconds). Expired: the cancel email came 0.79 to 2.5 seconds after the webhook, and the stock came back.
- Kafka stopped when Asha paid: the order was CONFIRMED with `sent_at` empty and no email. With Kafka and the catalog back, the invoice came 0.89 seconds after the catalog started.
- Redis stopped: the order still answered 201 in 0.039 seconds.
- Two catalogs, so two relays, and 40 finished orders: 40 messages, none twice.

## What is still open

- A payment that comes after the hold is over: the payment service logs that it needs a refund, and nothing does the refund yet. Homework 1.
- The checker asks once per waiting order. Many orders need a push from the payment service, or one call for many orders.
- The Redis copy is written before the commit. If MySQL rolls back after the Redis write, the copy is wrong until it ends, about 10 minutes (600 seconds plus up to 59 seconds of jitter).
