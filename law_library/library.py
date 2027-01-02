from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).parent
HEADING, STRONG, WEAK = 3.0, 2.0, 0.5   # a topic named in the heading, in the text, or only hinted at
CLOSE = 0.35                            # show a law only if it scores at least this share of the best one
# A law that is mainly about one of these says nothing about a clause that is not.
ONLY_IF_NAMED = set("""patent lease insolvency agency trademark foreign consumer stamp registration partnership guarantee
personal_data property custody merger goods loan copyright design arbitration board tax""".split())
COMMON = set("""a an and any are as at be been but by can for from has have if in into is it its may must no not of on
or other shall should such than that the their them there these they this those to under until upon was were when where which
who will with without agreement party parties contract clause act law person people""".split())


# Laws that an AI should always have at hand, because a clause of any kind can break them.
ALWAYS = ["ICA-23", "ICA-27", "ICA-28", "ICA-74", "ICA-13-19A"]
ALWAYS_FOR = {"employment": ["WAGE-3", "WAGE-17", "OSH-6", "IRC-40", "SSC-16"],
              "lease": ["TPA-105-108", "REG-17", "SRA-6"], "loan": ["LIM-3", "ICA-171"]}


@dataclass(frozen=True)
class Provision:
    id: str
    act: str
    section: str
    title: str
    says: str                 # our own plain words, not the text of the Act
    topics: tuple
    url: str
    in_force_from: str = ""
    applies_when: tuple = ()  # (fact, allowed values)

    @property
    def name(self):
        first = self.section.split()[0]
        if first in ("Article", "Articles", "Schedule", "Order", "NDI"):
            return f"{self.act}, {self.section}"
        return f"{self.act}, {'sections' if re.search(r',| to | and ', self.section) else 'section'} {self.section}"

    def possible(self, facts):
        """Could it matter for this contract? An unknown fact does not rule it out."""
        return all(facts.get(fact) is None or facts[fact] in allowed for fact, allowed in self.applies_when)


@lru_cache(maxsize=1)
def load() -> tuple:
    return tuple(
        Provision(p["id"], act["act"], p["section"], p["title"], p["says"], tuple(p["topics"]), p.get("url", act["url"]),
                  p.get("in_force_from", act.get("in_force_from", "")),
                  tuple((k, tuple(v)) for k, v in p.get("applies_when", {}).items()))
        for act in json.loads((HERE / "provisions.json").read_text("utf-8")) for p in act["provisions"])


@lru_cache(maxsize=1)
def _topics():
    found = json.loads((HERE / "topics.json").read_text("utf-8"))
    return {name: [re.compile(p, re.I | re.S) for p in patterns] for name, patterns in found.items()}


def _words(text):
    return {w[:6] for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in COMMON}


@lru_cache(maxsize=1)
def _word_weights():
    docs = [_words(f"{p.title} {p.says}") for p in load()]
    counts = {}
    for words in docs:
        for w in words:
            counts[w] = counts.get(w, 0) + 1
    return docs, {w: math.log(len(docs) / n) for w, n in counts.items()}


def topics_of(heading, text):
    scores = {}
    for topic, (strong, *weak) in _topics().items():
        score = HEADING * bool(strong.search(heading)) + STRONG * bool(strong.search(text))
        if weak and weak[0].search(text):
            score += WEAK
        if score:
            scores[topic] = score
    return scores


def matching(heading, text, facts=None, limit=5) -> list[Provision]:
    """The provisions that matter most for a clause, best first. Empty if none clearly does."""
    facts, topics, words = facts or {}, topics_of(heading, text), _words(f"{heading} {text}")
    docs, weights = _word_weights()
    scored = []
    for p, doc in zip(load(), docs):
        # A law's first topic is what it is mainly about.
        on_topic = sum(topics.get(t, 0) * (1 if i == 0 else 0.6) for i, t in enumerate(p.topics))
        if on_topic < 1 or not p.possible(facts) or (p.topics[0] in ONLY_IF_NAMED and p.topics[0] not in topics):
            continue
        shared = sum(weights[w] for w in doc & words) / math.sqrt(len(doc))
        scored.append((on_topic + 1.6 * shared, p))
    scored.sort(key=lambda pair: -pair[0])
    return [p for score, p in scored[:limit] if score >= CLOSE * scored[0][0]]


def always(facts=None) -> list[Provision]:
    by_id = {p.id: p for p in load()}
    return [by_id[i] for i in ALWAYS + ALWAYS_FOR.get((facts or {}).get("agreement_type"), [])]
