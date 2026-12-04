from __future__ import annotations

from dataclasses import dataclass
from typing import override

from .integer import Integer


@dataclass(frozen=True, eq=False, repr=False)
class IntMap:
    """The temporary immutable map for integer keys and values."""

    items: tuple[tuple[Integer, Integer], ...] = ()

    def get(self, key: Integer) -> Integer | None:
        for entry_key, value in self.items:
            if entry_key == key:
                return value
        return None

    def with_entry(self, key: Integer, value: Integer) -> IntMap:
        entry = (key, value)
        for index, (entry_key, _) in enumerate(self.items):
            if entry_key == key:
                return IntMap(self.items[:index] + (entry,) + self.items[index + 1 :])
        return IntMap((*self.items, entry))

    @override
    def __str__(self) -> str:
        return "<integer map>"
