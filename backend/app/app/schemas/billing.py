from pydantic import BaseModel


class StripeLink(BaseModel):
    url: str  # from Stripe; HttpUrl in Pydantic v2 would append "/" to bare hosts
