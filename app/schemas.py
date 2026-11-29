from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, field_validator
from app.config import settings


TicketCategory = Literal[
    "order_status",
    "billing_refund",
    "technical_issue",
    "account_access",
    "general_inquiry",
    "other",
]


class SupportRequest(BaseModel):
    customer_id: int = Field(..., gt=0, description="Positive unique customer ID")
    message: str = Field(..., min_length=1, description="Customer support message")

    @field_validator("message")
    @classmethod
    def validate_message_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty or whitespace only")
        if len(cleaned) > settings.max_message_length:
            raise ValueError(
                f"Message length exceeds maximum allowed ({settings.max_message_length} characters)"
            )
        return cleaned


class AIClassificationResult(BaseModel):
    category: TicketCategory = "other"
    requires_crm: bool = False


class SupportResponse(BaseModel):
    ticket_id: int
    customer_id: int
    message: str
    category: TicketCategory
    requires_crm: bool
    status: str
    created_at: datetime
