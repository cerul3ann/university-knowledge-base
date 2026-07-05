"""Shared response schemas."""

from pydantic import BaseModel


class HealthDependency(BaseModel):
    """Availability flag for a single backend dependency."""

    name: str
    available: bool


class HealthResponse(BaseModel):
    """Aggregated health status of the application and its dependencies."""

    status: str
    version: str
    dependencies: list[HealthDependency]


class ErrorBody(BaseModel):
    """Inner payload of an error response."""

    status_code: int
    message: str


class ErrorResponse(BaseModel):
    """Unified error envelope returned by all failing endpoints."""

    error: ErrorBody
