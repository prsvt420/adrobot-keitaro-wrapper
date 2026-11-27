from pydantic import BaseModel, Field


class ErrorResponseSchema(BaseModel):
    """HTTP error response schema."""

    detail: str = Field(description="Error description.")
