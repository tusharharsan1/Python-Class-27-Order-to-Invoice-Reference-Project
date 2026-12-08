# 2. Ask the payment service for a link, with Asha's own token. The order id is the idempotency key.
try:
    answer = await request.app.state.http.post(
        f"{settings.payment_service_url}/api/v1/payments",
        headers={"Authorization": authorization, "Idempotency-Key": str(order.id)},
        json={"order_ref": str(order.id), "amount": order.amount, "description": f"{order.quantity} x {order.title}",
              "gateway": settings.payment_gateway})
    answer.raise_for_status()
except httpx.HTTPError as error:
    await finish(order.id, "CANCELLED", "The payment service did not answer", cache)  # the stock goes back
    raise PaymentServiceError("Payments are not working right now. Please try again.") from error

payment = answer.json()
order.payment_id, order.payment_url = payment["id"], payment["payment_url"]
await db.commit()
return order
