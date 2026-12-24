"""Formato único de erro da API."""

from pydantic import BaseModel

from app.errors.messages import ErrorCode


class ErrorResponse(BaseModel):
    code: ErrorCode
    message: str
