cache = ProductCache(request.app.state.redis)
# 1. One short transaction: lock the product row, take the stock, save the order, refresh the copy in Redis.
async with db.begin():
    product = await db.get(Product, body.product_id, with_for_update=True,
                           options=[selectinload(Product.category)])
    if product is None:
        raise ProductNotFoundError(f"Product {body.product_id} not found")
    if product.stock < body.quantity:
        raise OutOfStockError(f"Only {product.stock} left of {product.title}")
    product.stock -= body.quantity
    order = Order(user_id=user["sub"], product_id=product.id, title=product.title, quantity=body.quantity,
                  amount=int(product.price * 100) * body.quantity, status="RESERVED",
                  created_at=utc_now(), reserved_until=utc_now() + timedelta(minutes=settings.hold_minutes))
    db.add(order)
    await cache.save(product.id, product_mapper.to_dict(product))  # the row is still locked: Redis follows MySQL in order
