"""Request base model: unknown fields are rejected (422), so clients cannot even send
fields such as confidence, verified status or score."""

from pydantic import BaseModel, ConfigDict


class InModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
