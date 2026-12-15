from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class SearchData:
    location: str
    check_in: date
    check_out: date
    guests: int
