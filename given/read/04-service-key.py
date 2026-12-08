def from_our_service(x_service_key: Annotated[str, Header()] = "") -> None:
    """For calls from another ShopNest service, which has no customer token. compare_digest takes the same time for any key."""
    if not settings.service_key or not hmac.compare_digest(x_service_key, settings.service_key):
        raise NotAuthenticatedError("Not authenticated")
