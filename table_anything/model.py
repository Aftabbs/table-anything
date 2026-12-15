"""Data passed between extraction, checks and the report."""

from dataclasses import dataclass, field


@dataclass
class Row:
    cells: list[str]
    page: int
    bbox: tuple[float, float, float, float]
    short_by: int = 0  # cells lost to a merge across columns
    number: int = 0  # 1-based data row number in the CSV


@dataclass
class Table:
    header: list[str]
    rows: list[Row] = field(default_factory=list)

    @property
    def pages(self) -> list[int]:
        return sorted({row.page for row in self.rows})


@dataclass(frozen=True)
class Flag:
    row: int
    page: int
    check: str
    reason: str
