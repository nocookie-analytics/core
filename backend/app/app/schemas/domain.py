from pydantic import BaseModel, ConfigDict

from app.schemas.types import IsoDatetime


# Shared properties
class DomainBase(BaseModel):
    domain_name: str | None = None
    public: bool = False


# Properties to receive on item creation
class DomainCreate(DomainBase):
    domain_name: str


# Properties to receive on item update
class DomainUpdate(DomainBase):
    pass


# Properties shared by models stored in DB
class DomainInDBBase(DomainBase):
    id: int
    domain_name: str
    public: bool
    owner_id: int
    model_config = ConfigDict(from_attributes=True)


# Properties to return to client
class Domain(DomainInDBBase):
    delete_at: IsoDatetime | None = None


# Properties properties stored in DB
class DomainInDB(DomainInDBBase):
    pass
