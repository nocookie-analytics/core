from pydantic import BaseModel, ConfigDict, EmailStr

from app.core.products import Plan
from app.schemas.types import IsoDatetime


# Shared properties
class UserBase(BaseModel):
    email: EmailStr | None = None
    is_active: bool | None = True
    is_superuser: bool = False
    full_name: str | None = None


# Properties to receive via API on creation
class UserCreate(UserBase):
    email: EmailStr
    password: str


# Properties to receive via API on update
class UserUpdate(UserBase):
    password: str | None = None


class UserStripeInfoUpdate(BaseModel):
    stripe_customer_id: str | None = None
    active_plan: Plan | None = None
    stripe_subscription_ref: str | None = None
    last_paid: IsoDatetime | None = None


class UserInDBBase(UserBase):
    id: int | None = None
    model_config = ConfigDict(from_attributes=True)


# Additional properties to return via API
class User(UserInDBBase):
    active_plan: Plan
    delete_at: IsoDatetime | None = None


class UserForAdmin(UserInDBBase):
    active_plan: Plan
    delete_at: IsoDatetime | None = None
    created: IsoDatetime


# Additional properties stored in DB
class UserInDB(UserInDBBase):
    hashed_password: str
