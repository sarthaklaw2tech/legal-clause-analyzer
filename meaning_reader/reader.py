"""Decide which problems a clause may have, from the meaning of each of its sentences."""
import json
import re
from functools import lru_cache
from pathlib import Path

from rulebook.engine import _durations

FOLDER = Path(__file__).resolve().parent
MODEL = FOLDER / "model"
TOPICS = FOLDER / "topics.json"

ON = ("The everyday-wording reader is on. It runs on this computer. What it finds may be wrong, and it can "
      "miss problems, so read those clauses yourself.")
OFF = "The everyday-wording reader is off, so problems written in an unusual way are more likely to be missed. "

# A full stop after these does not end a sentence.
_SHORT = re.compile(r"\b(?:rs|no|nos|mr|mrs|ms|dr|ltd|pvt|co|art|inc|sec|cl|viz|etc|i\.e|e\.g|a\.m|p\.m)\.$", re.I)
_NUMBER = re.compile(r"^\W*(?:\(?(?:\d+(?:\.\d+)*|[a-z]|[ivx]+)[.)]\s*)+", re.I)

# "The parties agree as follows:" leads in to the terms and is not one itself.
_LEAD_IN = re.compile(r"\bas follows\W*$", re.I)

_DATE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\b")
# The time may run from something uncertain, so a short time does not settle it.
_WAITS = re.compile(r"\b(?:only|until|unless|first|clearance|signed|funds)\b|\breceiv\w+ (?:money|payment|its)\b", re.I)


class Reader:
    """Call it with the text of a clause. It returns the hits that rulebook.check_clause expects."""

    def __init__(self, network, topics, sure):
        self.topics = topics
        self.sure = sure  # how sure the model must be, from 0 to 1
        self._labels = network.labels
        self._probabilities = lru_cache(maxsize=4096)(network.probabilities)

    def __call__(self, text):
        best = {}
        for sentence in sentences(text):
            name, sure = self.best(sentence)
            if sure >= self.sure and not _in_time(sentence, self.topics[name]) and sure > best.get(name, (0, ""))[0]:
                best[name] = (sure, sentence)
        hits = []
        for name, (sure, sentence) in sorted(best.items(), key=lambda b: -b[1][0]):
            topic = self.topics[name]
            hits += [{"rule_id": rule, "finding": topic["finding"], "suggestion": topic["suggestion"],
                      "quote": sentence} for rule in topic["rules"]]
        return hits

    def best(self, sentence):
        """The problem that fits one sentence best, and how sure the model is of it."""
        p = self._probabilities(sentence)
        n = max((i for i, label in enumerate(self._labels) if label in self.topics), key=lambda i: p[i])
        return self._labels[n], float(p[n])

    def tidy(self, findings):
        """Keep one finding for each problem. A topic can lead to two rules, and a rule that
        matched the clause itself always counts for more."""
        by_rule = {f["rule_id"] for f in findings if f.get("found_by") != "meaning"}
        kept, seen = [], set()
        for f in findings:
            if f.get("found_by") == "meaning":
                topic = next(t for t in self.topics.values() if f["rule_id"] in t["rules"] and t["finding"] == f["finding"])
                if topic["finding"] in seen or by_rule & {*topic["rules"], *topic.get("same_as", [])}:
                    continue
                seen.add(topic["finding"])
            kept.append(f)
        return kept


def _in_time(sentence, topic):
    """The model reads numbers badly. If every time in the sentence is within the legal limit, it is fine."""
    limit = topic.get("fine_within_days")
    if limit is None or _WAITS.search(sentence):
        return False
    times = [days for days, _ in _durations(sentence.lower(), "")]
    if limit < 28:
        times += [int(day) for day in _DATE.findall(sentence)]
    return bool(times) and max(times) <= limit


def sentences(text):
    """Split a clause into sentences, without clause numbers, lead-in lines and very short pieces."""
    found = []
    for line in re.split(r"\n+", text):
        start = ""
        for piece in re.split(r"(?<=[.;?!])\s+", line.strip()):
            start = f"{start} {piece}".strip()
            if not _SHORT.search(start):
                found.append(start)
                start = ""
        found.append(start)
    found = [" ".join(_NUMBER.sub("", s).split()) for s in found]
    return [s for s in found if len(s.split()) >= 4 and not _LEAD_IN.search(s)]


@lru_cache(maxsize=1)
def load_reader():
    """Return (reader, note for the user). The reader is None if it cannot run on this computer."""
    try:
        from .network import Network
    except ImportError:
        return None, OFF + "It needs the numpy package, which is not installed here."
    try:
        network = Network(MODEL)
        settings = json.loads((MODEL / "settings.json").read_text(encoding="utf-8"))
        topics = json.loads(TOPICS.read_text(encoding="utf-8"))
        return Reader(network, topics, settings["sure"]), ON
    except (OSError, ValueError, KeyError):
        return None, OFF + "Its files are missing or damaged. Download the project again."
