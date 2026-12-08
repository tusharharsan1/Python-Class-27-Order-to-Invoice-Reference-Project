            await producer.send_and_wait("orders", key=str(order.id).encode(), value=event_of(order))
            order.sent_at = utc_now()
