# Homework answers: Class 17

These files are **red on purpose** until you make the fix. They are not in `tests/`, so `pytest -q` stays green. Run them by name.
Every answer was run on Python 3.14, MySQL 8.4.11, in this project (12 Nov 2026): red before the fix, green after it.

## 1. Two more bugs that a test finds

**a. The `%` in a search.** `GET /api/v1/products?keyword=%25` returns every product, because `%` and `_` typed by a user act as wildcards in SQL.
Answer: `test_keyword_wildcards.py` (two tests, both red). The fix is two lines in `ProductRepository.search`, in `app/repositories/product_repository.py`:

```python
            word = query.keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")  # a % or _ typed by the user is only a letter
            stmt = stmt.where(Product.title.ilike(f"%{word}%", escape="\\"))
```

Check: `pytest -q tests homework/test_keyword_wildcards.py` prints `87 passed`.

**b. A price too big for the column.** The column is `DECIMAL(19,2)`: 17 digits before the point. A bigger price gives `500` (MySQL error 1264).
Answer: `test_price_limit.py` (red). The fix is one rule in `ProductCreate`, in `app/schemas/product.py`: `price: Decimal = Field(gt=0, max_digits=19, decimal_places=2)`.
Check: `pytest -q tests homework/test_price_limit.py` prints `86 passed`.

## 2. The promise of the breaker

The docstring of `CircuitBreaker` says: "After a rest, it lets one call try again." Does it? `test_breaker_one_trial.py` asks: after the rest, the first `allow()` is `True`, and a second `allow()` must be `False`. It is `True`: **every** call goes through while the breaker is half open.
We did **not** fix this one. A good fix needs two parts: remember that one call is already trying, and make sure that every way out of that call (a good answer, a bad answer, **and an empty answer from Groq**) tells the breaker the result. Without the second part, an empty answer would leave the breaker half open for ever. Stretch: do both parts, and write the test for the empty answer first.

## 3. The leak

**Closed.** The leak was in the test helper of `AuthClient`. When the shop started to check tokens itself, `AuthClient` and its tests were deleted, so the leak is gone. (The lesson stays: a test that changes a global thing must undo it. Use `mocker.patch`, not an assignment.)

## 4. Branches

Run `pytest -q tests --cov=app --cov-branch`. Our number: `97%` (357 statements, 46 branches, 4 partial). A **partial** line is an `if` that was only ever taken one way. Write one line: which `if` is it, and what test takes the other way?

## 5. Write the list first

**Closed with `AuthClient`.** Do the same with the new `current_user` in `app/core/security.py`: write on paper the cases that you would test (the finished project has 18 tests of the token check). Then compare with `tests/test_token_check.py` and `tests/test_role_claim.py`.

## Tools we only named

`Hypothesis` (the computer invents the inputs), `pytest-randomly` (random order, finds tests that depend on each other), `mutmut` (breaks your code by itself, our "mutation by hand" done by a tool), `Testcontainers` (a real MySQL in Docker, for later), `Pact` (contract tests between two services), `time-machine` (moves the clock, instead of patching `time`).

*After the class on tokens, the numbers of tests in this file change (the tests of `AuthClient` are gone, and the tests of the token check are new). Run the commands and read the new number.*
