# Rules for agents in this project

- MySQL is the truth about stock and orders. Redis is only a copy. Change the stock only under `with_for_update`, and write the Redis copy inside the same lock with `ProductCache.save`.
- A change of an order goes through `finish()`. `finish()` changes only an order that is still RESERVED, so the stock goes back once. Never give stock back anywhere else.
- Never cancel an order when the payment service does not answer. No answer is not a "no".
- The catalog calls the payment service with httpx, because it needs the answer. Do not put Kafka between them.
- The order row is the outbox. Never send to Kafka inside the request. Set `status` and leave `sent_at` empty, and the relay sends it.
- The `event_id` of an order is `"{order_id}:{status}"`. It must stay the same when the same event is sent again, so the reader can skip it.
- The internal door of the payment service needs `X-Service-Key`, checked with `hmac.compare_digest`. Never put the key in a file, a log or a test that is pushed.
- Prices come from our own table, never from the customer.
- The email of an order comes from the user service (`GET /users/me` with the customer's token) when she orders. It is kept in the order row and sent in the order event. Do not keep copies of emails anywhere else.
- Tests need no Kafka and no payment service. Use the fakes in `catalog/tests/test_orders.py` and `notification-service/tests`.
