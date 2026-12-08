cache = ProductCache(request.app.state.redis)
# 0. Where do her emails go? We ask the user service with her own token, before we touch the stock.
try:
    me = await request.app.state.http.get(f"{settings.user_service_url}/api/v1/users/me",
                                         headers={"Authorization": authorization})
    me.raise_for_status()
except httpx.HTTPError as error:
    raise AuthServiceError("We could not reach your account right now. Please try again.") from error

# 1. One short transaction: lock the product row, take the stock, save the order, refresh the copy in Redis.
async with db.begin():
    product = await db.get(Product, body.product_id, with_for_update=True,
                           options=[selectinload(Product.category)])
    if product is None:
        raise ProductNotFoundError(f"Product {body.product_id} not found")
    if product.stock < body.quantity:
        raise OutOfStockError(f"Only {product.stock} left of {product.title}")
    product.stock -= body.quantity
    order = Order(user_id=user["sub"], email=me.json()["email"], product_id=product.id, title=product.title, quantity=body.quantity,
                  amount=int(product.price * 100) * body.quantity, status="RESERVED",
                  created_at=utc_now(), reserved_until=utc_now() + timedelta(minutes=settings.hold_minutes))
    db.add(order)
    await cache.save(product.id, product_mapper.to_dict(product))  # the row is still locked: Redis follows MySQL in order
