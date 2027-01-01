"""Count what the everyday-wording reader flags in published contracts, to look for wrong flags.

    python scripts/count_flags_on_contracts.py CUADv1.json [first contract] [last contract]

CUADv1.json is in data.zip at https://github.com/TheAtticusProject/cuad (licence CC BY 4.0). Its
contracts are mostly American, so some flags are right, such as a foreign court. Read each one.
Contracts 200 to 379 were not used for training. The default is 320 to 379. It takes a minute.
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from meaning_reader import load_reader  # noqa: E402
from meaning_reader.contracts import contracts  # noqa: E402
from meaning_reader.reader import sentences  # noqa: E402


def main():
    if len(sys.argv) not in (2, 4):
        sys.exit(__doc__)
    first, last = map(int, sys.argv[2:] or (320, 379))
    reader, note = load_reader()
    if reader is None:
        sys.exit(note)
    count, flags = 0, []
    for text in contracts(sys.argv[1])[first:last + 1]:
        found = [s for s in sentences(text) if 6 <= len(s.split()) <= 150]
        for sentence in random.Random(2).sample(found, min(50, len(found))):
            count += 1
            topic, sure = reader.best(sentence)
            if sure >= reader.sure:
                flags.append(f"{topic} {sure:.2f} {sentence[:300]}")
    print(f"{len(flags)} flags in {count} sentences", *sorted(flags), sep="\n")


if __name__ == "__main__":
    main()
