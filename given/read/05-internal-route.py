@router.get("/internal/{payment_id}", response_model=PaymentOut, dependencies=[Depends(from_our_service)])
async def payment_for_our_service(payment_id: uuid.UUID, service: PaymentService = Depends(get_payment_service)):
    payment = await service.repo.by_id(payment_id)
    if payment is None:
        raise PaymentNotFoundError("No such payment")
    return payment
