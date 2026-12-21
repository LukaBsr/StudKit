"""Measure a port market against its frozen JSON and explicit placement fixtures."""

import json
from pathlib import Path

from .districts import measure

PORT = Path("examples/markets/port")

if __name__ == "__main__":
    print(json.dumps(measure(PORT)))
