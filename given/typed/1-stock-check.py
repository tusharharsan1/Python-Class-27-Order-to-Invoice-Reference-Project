        if product.stock < body.quantity:
            raise OutOfStockError(f"Only {product.stock} left of {product.title}")
        product.stock -= body.quantity
