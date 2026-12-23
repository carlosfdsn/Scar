import os
from pathlib import Path


os.environ.setdefault(
    "SCAR_DATA_DIR",
    str(Path(__file__).resolve().parents[1] / ".tmp" / "scar-test-data"),
)
