from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TransactionPayload(BaseModel):
    transaction_id: Optional[str] = None
    sender_account: str
    receiver_account: str
    amount: float
    timestamp: Optional[str] = None
    transaction_type: str = "transfer"
    location: str = "unknown"
    device_id: str = "unknown"
    risk_score: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class StreamStartPayload(BaseModel):
    simulate: bool = True
    rate_per_second: int = 1000


class PredictPayload(BaseModel):
    account_id: Optional[str] = None
    transaction_id: Optional[str] = None


class AccountResponse(BaseModel):
    account_id: str
    account_type: str
    risk_level: str
    risk_score: float
    recent_transactions: List[Dict[str, Any]]
    graph_summary: Dict[str, Any]


class AnalyticsResponse(BaseModel):
    total_transactions: int
    total_accounts: int
    fraud_alerts: int
    graph_summary: Dict[str, Any]
