# Rules for agents in this project

- Ids of rows are UUID version 7. Make them with `new_id()` in `app/core/ids.py`. Do not use a plain number as an id.
- Change the database only with an Alembic migration file. Never run `create_all` on a real database. Never run `alembic upgrade` yourself: a person runs it, after a backup.
- A migration file must not import code from `app/`. The app changes later, and an old migration file must still run.
- When the shape of an API changes (an id type, an input), list the other programs that call it, for example the tool cards of `catalog-mcp`.
- Tests never call the real network. Use `respx_mock`: a call that is not mocked must fail the test.
- A test that deletes rows runs only on a database whose name ends with `_test`. Use the `engine` fixture, which checks it. Never point a test at `shopnest`.
- A price has at most two decimals. The rule lives in `ProductCreate`.
- A bug fix starts with a test that fails for the right reason. Show the red result before you change the code.
- Every key in Redis starts with `shopnest:` and has a time to live. A `SET` without `ex=` is a bug.
- A failing Redis must never fail a request. Every Redis call for products goes through `ProductCache.ask`, which logs and goes on.
- When a row changes, delete its key after the commit. Do not write the new value into the cache.
