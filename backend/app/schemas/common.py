from pydantic import BaseModel


class HealthDependency(BaseModel):
    name: str
    available: bool


class HealthResponse(BaseModel):
    status: str
    version: str
    dependencies: list[HealthDependency]


class ErrorBody(BaseModel):
    status_code: int
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody
