"""Pydantic models for API requests and responses"""

from pydantic import BaseModel
from typing import Optional, Dict, Any


class OutboundCallRequest(BaseModel):
    to_phone: str
    from_country: str = "us"
    agent_id: Optional[str] = None


class CallStatusRequest(BaseModel):
    call_id: str
#qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq

class DatabaseQueryRequest(BaseModel):
    query: Optional[str] = ""
    phone: Optional[str] = None
    session_id: str


class CallEndedWebhook(BaseModel):
    """Webhook payload from Millis when a call ends"""
    call_id: Optional[str] = None
    session_id: Optional[str] = None
    phone_number: Optional[str] = None
    to_phone: Optional[str] = None
    from_phone: Optional[str] = None
    transcription: Optional[str] = None
    transcript: Optional[str] = None
    status: Optional[str] = None
    duration: Optional[int] = None
    duration_seconds: Optional[int] = None
    
    class Config:
        extra = "allow"  # Allow additional fields from Millis

