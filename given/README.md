# The files of the order class

`given/` stands next to your services: `catalog/`, `payment-service/`, `notification-service/` and `user-auth-service/`.

| Folder | What it is | When |
|---|---|---|
| `starter/` | The `orders` table and its migration, the new settings, the order schemas, three errors and `aiokafka` for the catalog. The service key setting for the payment service | Copied before class |
| `pieces/` | Whole files, in the order of the class. Three of them have one line `# TYPE IN CLASS`, where you type a few lines | Pasted in class, one at a time |
| `typed/` | The three spots that are typed in class: the stock check, the `RESERVED` guard, and sending the event with `sent_at` | When you are behind |
| `read/` | The parts of the pasted files that we read together with the cursor | To read again after class |
| `apply.sh` | A shortcut that copies the pieces of one part at once, with the typed lines filled in | Only when you are late |

## Before class

Run this in the folder that holds `given/` and your services:

```bash
cp -R given/starter/catalog/. catalog/
cp -R given/starter/payment-service/. payment-service/
cd catalog && source .venv/bin/activate && pip install -r requirements.txt && alembic upgrade head
```

## Where each piece goes

| Part | Open this file | Paste it into | In class |
|---|---|---|---|
| 3 | `pieces/01-notification-app-main.py` | `notification-service/app/main.py` | pasted (one new line) |
| 4 | `pieces/02-catalog-app-routers-orders.py` | `catalog/app/routers/orders.py` (new) | pasted, then type `typed/1-stock-check.py` at the marked line |
| 4 | `pieces/03-catalog-app-main.py` | `catalog/app/main.py` | pasted |
| 6 | `pieces/04-catalog-app-services-order_jobs.py` | `catalog/app/services/order_jobs.py` | pasted, then type `typed/2-still-reserved.py` at the marked line |
| 6 | `pieces/05-catalog-app-routers-orders.py` | `catalog/app/routers/orders.py` | pasted, read together (`read/02-pay-call.py`) |
| 7 | `pieces/06-payment-app-core-security.py` | `payment-service/app/core/security.py` | pasted, read together |
| 7 | `pieces/07-payment-app-routers-payments.py` | `payment-service/app/routers/payments.py` | pasted, read together |
| 8 | `pieces/08-catalog-app-services-order_jobs.py` | `catalog/app/services/order_jobs.py` | pasted, read together (`read/06-check.py`) |
| 8 | `pieces/09-catalog-app-main.py` | `catalog/app/main.py` | pasted |
| 9 | `pieces/10-catalog-app-services-order_jobs.py` | `catalog/app/services/order_jobs.py` | pasted, then type `typed/3-send-and-mark.py` at the marked line |
| 9 | `pieces/11-catalog-app-main.py` | `catalog/app/main.py` | pasted |
| 10 | `pieces/12-notification-app-events.py` | `notification-service/app/events.py` | pasted |
| 10 | `pieces/13-notification-app-main.py` | `notification-service/app/main.py` | pasted, read together (`read/08-handle-order.py`) |

The shortcut, in the folder of the right service: `bash ../given/apply.sh 4` (the catalog: 4, 6, 8, 9; the payment service: 7; the notification service: 3, 10).
