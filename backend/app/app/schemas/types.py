import datetime
from typing import Annotated

from pydantic import PlainSerializer

# Serialise like Pydantic v1 / datetime.isoformat() ("+00:00", not "Z"),
# so API responses stay byte-for-byte the same for the frontend
IsoDatetime = Annotated[
    datetime.datetime,
    PlainSerializer(lambda d: d.isoformat(), return_type=str, when_used="json"),
]
