from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class DataEnvelope(BaseModel, Generic[T]):
    """Single-item response: { data: ... } (shape the frontend api client expects)."""

    data: T


class Pagination(BaseModel):
    page: int
    pageSize: int
    pageCount: int
    total: int


class ListMeta(BaseModel):
    pagination: Pagination


class ListEnvelope(BaseModel, Generic[T]):
    """List response: { data: [...], meta: { pagination } }."""

    data: list[T]
    meta: ListMeta
