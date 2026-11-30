from dataclasses import dataclass
from pathlib import Path


@dataclass
class Paths:
    card_file: Path
    bank_cert: Path
    client_cert: Path
