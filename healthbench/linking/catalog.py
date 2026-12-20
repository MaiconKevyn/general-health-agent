"""Small, in-memory categorical profiles. No raw rows or question data."""

from pydantic import BaseModel, ConfigDict


class Category(BaseModel):
    model_config = ConfigDict(frozen=True)
    table: str
    column: str
    values: tuple[str, ...]


class DatabaseCatalog(BaseModel):
    model_config = ConfigDict(frozen=True)
    categories: tuple[Category, ...]
