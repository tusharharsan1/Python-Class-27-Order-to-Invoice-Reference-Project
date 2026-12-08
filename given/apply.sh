#!/bin/bash
# A shortcut for when you are late. It copies the same files that the script tells you to paste, all at once.
# The folder given/ stands next to your services. Run the script inside the folder of one service:
#   in the notification service:  bash ../given/apply.sh 3     as it is at the end of Part 3   (keep the email of each new customer)
#                                 bash ../given/apply.sh 10    ... at the end of Part 10        (the invoice and the cancel email)
#   in the catalog:               bash ../given/apply.sh 4     ... at the end of Part 4         (place an order: lock, stock, Redis)
#                                 bash ../given/apply.sh 6     ... at the end of Part 6         (the payment link, and finish)
#                                 bash ../given/apply.sh 8     ... at the end of Part 8         (the checker asks about payments)
#                                 bash ../given/apply.sh 9     ... at the end of Part 9         (the relay sends the order events)
#   in the payment service:       bash ../given/apply.sh 7     ... at the end of Part 7         (the door for our own services)
set -e
P="$(cd "$(dirname "$0")" && pwd)/pieces"
T="$(cd "$(dirname "$0")" && pwd)/typed"
fill() {  # puts the lines of given/typed back where a pasted file says "TYPE IN CLASS"
  python3 - "$1" "$T" <<'PY'
import sys, pathlib
f, t = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
out = []
for line in f.read_text().splitlines(keepends=True):
    out.append((t / line.split("given/typed/")[1].strip()).read_text() if "# TYPE IN CLASS:" in line else line)
f.write_text("".join(out))
PY
}
catalog()       { [ -f app/services/product_cache.py ] || { echo "Run this in the folder of the catalog"; exit 1; }; }
payments()      { [ -f app/services/payment_service.py ] || { echo "Run this in the folder of the payment service"; exit 1; }; }
notifications() { [ -f app/mailer.py ] || { echo "Run this in the folder of the notification service"; exit 1; }; }
case "$1" in
  3)  notifications; cp "$P/01-notification-app-main.py" app/main.py; echo "ok: app/main.py" ;;
  4)  catalog; cp "$P/02-catalog-app-routers-orders.py" app/routers/orders.py; fill app/routers/orders.py; cp "$P/03-catalog-app-main.py" app/main.py
      echo "ok: app/routers/orders.py, app/main.py" ;;
  6)  catalog; cp "$P/03-catalog-app-main.py" app/main.py; cp "$P/04-catalog-app-services-order_jobs.py" app/services/order_jobs.py; fill app/services/order_jobs.py
      cp "$P/05-catalog-app-routers-orders.py" app/routers/orders.py; echo "ok: Part 4, app/services/order_jobs.py, app/routers/orders.py" ;;
  7)  payments; cp "$P/06-payment-app-core-security.py" app/core/security.py; cp "$P/07-payment-app-routers-payments.py" app/routers/payments.py
      echo "ok: app/core/security.py, app/routers/payments.py" ;;
  8)  catalog; cp "$P/05-catalog-app-routers-orders.py" app/routers/orders.py; cp "$P/08-catalog-app-services-order_jobs.py" app/services/order_jobs.py
      cp "$P/09-catalog-app-main.py" app/main.py; echo "ok: Part 6, app/services/order_jobs.py, app/main.py" ;;
  9)  catalog; cp "$P/05-catalog-app-routers-orders.py" app/routers/orders.py; cp "$P/10-catalog-app-services-order_jobs.py" app/services/order_jobs.py; fill app/services/order_jobs.py
      cp "$P/11-catalog-app-main.py" app/main.py; echo "ok: Part 8, app/services/order_jobs.py, app/main.py" ;;
  10) notifications; cp "$P/12-notification-app-events.py" app/events.py; cp "$P/13-notification-app-main.py" app/main.py
      echo "ok: app/events.py, app/main.py" ;;
  *)  echo "usage: bash ../given/apply.sh 4 | 6 | 8 | 9 (catalog)   7 (payment service)   3 | 10 (notification service)"; exit 1 ;;
esac
