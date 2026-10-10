from typing import Any

from pydantic import BaseModel

from app.shared.errors import AppError


def patch(row: object, body: BaseModel, nullable: set[str]) -> list[str]:
    """Applies the fields present in a PATCH body. null clears optional fields only."""
    changes: dict[str, Any] = body.model_dump(exclude_unset=True)
    for key, value in changes.items():
        if value is None and key not in nullable:
            raise AppError(f"{key.replace('_', ' ').capitalize()} cannot be empty", code="invalid_value")
    for key, value in changes.items():
        setattr(row, key, value)
    return sorted(changes)
