        if order.status != "RESERVED":
            return  # somebody finished this order first: do nothing twice
