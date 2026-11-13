"""Request models for the human approval API."""

from typing import Literal

from pydantic import BaseModel, Field


class ApprovalDecisionRequest(BaseModel):
    """Only user-entered approval decision fields."""

    model_config = {"extra": "forbid"}

    decision_status: Literal["APPROVED", "REJECTED"]

    reason: str = Field(
        min_length=1,
        max_length=2000,
        pattern=r".*\S.*",
    )



class ApprovalCreationRequest(BaseModel):
    """User-entered fields for creating an approval request."""

    model_config = {"extra": "forbid"}

    invoice_id: str = Field(
        min_length=1,
        max_length=30,
        pattern=r"^\S+$",
    )

    proposed_action: str = Field(
        min_length=1,
        max_length=100,
        pattern=r".*\S.*",
    )
