from __future__ import annotations
import copy
import re

MONEY_REGEX = re.compile(r"([0-9]+)\.([0-9]{2})")


class Money:
    _cents: int

    def __init__(self, val: str):
        match = MONEY_REGEX.fullmatch(val)
        if match is None:
            raise ValueError(f"Can't parse {val} as money.")

        self._cents = int(match.group(1), base=10) * 100 + int(match.group(2), base=10)

    @property
    def dollars(self) -> int:
        return self._cents // 100

    def evil_as_float(self) -> float:
        """What the hell, man."""
        return self._cents / 100

    @property
    def cents(self) -> int:
        return self._cents % 100

    def __lt__(self, other: Money):
        return self._cents < other._cents

    def __add__(self, other: Money):
        new = copy.copy(self)
        new._cents += other._cents
        return new

    def __sub__(self, other: Money):
        new = copy.copy(self)
        new._cents -= other._cents
        return new

    def checked_sub(self, other: Money):
        if self < other:
            raise ValueError("Subtraction would overflow.")

        return self - other

    def __str__(self) -> str:
        return f"{self.dollars}.{self.cents:02}"
