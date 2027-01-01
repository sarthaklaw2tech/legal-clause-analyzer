"""Read the published contracts of the CUAD collection, for training and testing only."""
import json
import random
import re
from pathlib import Path


def contracts(path):
    """The published contracts in a fixed random order. Numbers 200 to 379 are kept for testing."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))["data"]
    random.Random(1).shuffle(data)
    return [re.sub(r"(?<![.;:])\n+(?=[a-z(])", " ", re.sub(r"[ \t]+", " ", d["paragraphs"][0]["context"])) for d in data]
