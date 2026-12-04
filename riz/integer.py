from dataclasses import dataclass
from typing import cast, override


@dataclass(frozen=True)
class Integer:
    value: int

    @override
    def __str__(self) -> str:
        try:
            return str(self.value)
        except ValueError:
            # Python's decimal digit limit can be smaller than a Riz integer.
            chunk_size = 256
            base = cast(int, 10 ** chunk_size)
            remaining = abs(self.value)
            chunks: list[str] = []
            while remaining >= base:
                remaining, chunk = divmod(remaining, base)
                chunks.append(f"{chunk:0{chunk_size}d}")
            chunks.append(str(remaining))
            sign = "-" if self.value < 0 else ""
            return sign + "".join(reversed(chunks))
