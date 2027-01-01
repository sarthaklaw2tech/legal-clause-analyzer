"""Train the everyday-wording model again. Only needed after changing the examples.

    python -m pip install torch transformers numpy
    python meaning_reader/training/train.py <folder with BAAI/bge-small-en-v1.5> <CUADv1.json>

The folder needs config.json, model.safetensors and vocab.txt. CUADv1.json is in data.zip at
https://github.com/TheAtticusProject/cuad (licence CC BY 4.0). Ordinary sentences from those
published contracts teach the model what formal drafting looks like. It takes about 15 minutes
on a laptop, and the result differs slightly between computers. Then run scripts/measure_meaning_reader.py and the tests.
"""
import csv
import json
import math
import random
import re
import sys
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))

from meaning_reader.contracts import contracts  # noqa: E402
from meaning_reader.network import Network  # noqa: E402
from meaning_reader.reader import sentences  # noqa: E402

OUT = HERE.parent / "model"
EPOCHS, BATCH, RATE, SMOOTH, SEED = 8, 16, 1e-4, 0.05, 5
SURE = 0.5
ANY_FINE = "any"  # an acceptable clause that is not tied to one topic

# Names for the same party or thing. They are swapped while training, so that the model
# does not depend on who is called what.
SAME = [["tenant", "lessee", "licensee", "renter"], ["landlord", "lessor", "licensor", "owner"],
        ["company", "firm", "employer", "organisation"], ["employee", "worker", "staff member", "executive"],
        ["lender", "bank", "financier", "finance company"], ["borrower", "debtor", "loanee"],
        ["customer", "consumer", "client", "buyer"], ["supplier", "vendor", "seller"],
        ["contractor", "service provider", "agency"], ["shall", "will", "must"],
        ["agreement", "contract", "deed"], ["house", "flat", "premises", "shop"]]
GROUP = {word: group for group in SAME for word in group}
WORDS = re.compile(r"\b(" + "|".join(sorted(GROUP, key=len, reverse=True)) + r")\b", re.I)


# A published contract can hold real problems. Sentences with these words are left out, so that
# a problem is not learned as acceptable.
MAY_BE_PROBLEM = re.compile(
    r"liab|indemn|court|jurisdiction|governed|arbitrat|bankrupt|insolv|sole|discretion|waive|releas|terminat|compet|"
    r"solicit|hire|territor|resell|resale|refund|penalt|interest|works? made|assign|withh|deduct|\bany time|"
    r"without notice|days|months|retain|harmless|final|unilateral|reserves|\.{4}|\*{2}|_{3}", re.I)


def ordinary_sentences(path, count=800):
    rng, found = random.Random(SEED), []
    for text in contracts(path)[:200]:
        fit = [s for s in sentences(text) if 6 <= len(s.split()) <= 60 and not MAY_BE_PROBLEM.search(s)]
        found += rng.sample(fit, min(8, len(fit)))
    return rng.sample(sorted(set(found)), count)


def examples(path):
    """(text, label) pairs. A label is a topic, or "ok:" and a topic for a clause that looks like it but is fine."""
    topics = json.loads((HERE.parent / "topics.json").read_text(encoding="utf-8"))
    topic_of = {rule: name for name, topic in topics.items() for rule in topic["rules"]}
    topic_of.update({"CON-08": "no_liability", "MSM-06": "slow_payment", "LSE-01": "no_registration",
                     "ARB-03": "sole_arbitrator"})
    found = {}
    for row in _rows(HERE / "examples.csv"):
        found[row["text"]] = row["topic"] if row["label"] == "problem" else "ok:" + row["topic"]
    for row in _rows(ROOT / "tests" / "wordings.csv"):
        label = topic_of.get(row["rule_id"], "ok:other") if row["label"] == "problem" else ANY_FINE
        found.setdefault(" ".join(row["clause_text"].split()), label)
    for text in ordinary_sentences(path):
        found.setdefault(text, ANY_FINE)
    return list(found.items())


def _rows(path):
    with open(path, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def swap_names(text, rng):
    chosen = {}

    def other(match):
        word = match[0].lower()
        if word not in chosen:
            chosen[word] = rng.choice(GROUP[word]) if rng.random() < 0.5 else word
        return chosen[word].capitalize() if match[0][0].isupper() else chosen[word]
    return WORDS.sub(other, text)


class Model(torch.nn.Module):
    def __init__(self, folder, labels):
        super().__init__()
        self.body = AutoModel.from_pretrained(folder, dtype=torch.float32, attn_implementation="eager",
                                              add_pooling_layer=False)
        self.labels = torch.nn.Linear(2 * self.body.config.hidden_size, labels)
        self.drop = torch.nn.Dropout(0.1)

    def forward(self, batch):
        longest = max(map(len, batch))
        ids = torch.tensor([row + [0] * (longest - len(row)) for row in batch])
        mask = torch.tensor([[1] * len(row) + [0] * (longest - len(row)) for row in batch])
        x = self.body(input_ids=ids, attention_mask=mask, token_type_ids=torch.zeros_like(ids)).last_hidden_state
        weight = mask.unsqueeze(-1).to(x.dtype)
        return self.labels(self.drop(torch.cat([x[:, 0], (x * weight).sum(1) / weight.sum(1)], -1)))


def train(folder, pairs, labels, cut):
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)
    model = Model(folder, len(labels)).train()
    target = np.array([labels.index(label) if label != ANY_FINE else len(labels) for _, label in pairs])
    fine = [n for n, label in enumerate(labels) if label.startswith("ok:")]
    optimiser = torch.optim.AdamW([{"params": model.body.parameters(), "lr": RATE},
                                   {"params": model.labels.parameters(), "lr": RATE * 20}], weight_decay=0.01)
    steps = EPOCHS * math.ceil(len(pairs) / BATCH * 1.05)
    plan = torch.optim.lr_scheduler.LambdaLR(
        optimiser, lambda s: min((s + 1) / (steps * 0.1), max(0, (steps - s) / (steps * 0.9))))
    for epoch in range(EPOCHS):
        names = random.Random(SEED * 100 + epoch)
        ids = [cut(swap_names(text, names)) for text, _ in pairs]
        total = 0
        for rows in _batches(ids, rng):
            want = torch.tensor(target[rows])
            logs = torch.log_softmax(model([ids[n] for n in rows]), -1)
            one = logs.gather(1, want.clamp(max=len(labels) - 1)[:, None])[:, 0]
            either = torch.logsumexp(logs[:, fine], 1)
            loss = -((1 - SMOOTH) * torch.where(want == len(labels), either, one) + SMOOTH * logs.mean(1)).mean()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimiser.step()
            plan.step()
            optimiser.zero_grad()
            total += loss.item() * len(rows)
        print(f"Round {epoch + 1} of {EPOCHS}: loss {total / len(pairs):.3f}", flush=True)
    return model.eval()


def _batches(ids, rng):
    """Random groups of clauses of a similar length, which is faster than mixing long and short ones."""
    batches = []
    for chunk in np.array_split(rng.permutation(len(ids)), max(1, len(ids) // (BATCH * 8))):
        chunk = sorted(chunk, key=lambda n: len(ids[n]))
        batches += [chunk[i:i + BATCH] for i in range(0, len(chunk), BATCH)]
    return [batches[n] for n in rng.permutation(len(batches))]


def save(model, labels, folder):
    """Write the files that network.py reads."""
    old = {name: value.detach().numpy().astype(np.float32) for name, value in model.state_dict().items()}
    new = {"word": old["body.embeddings.word_embeddings.weight"],
           "position": old["body.embeddings.position_embeddings.weight"][:256]
           + old["body.embeddings.token_type_embeddings.weight"][0]}

    def copy(name, source, turn=True):
        weight = old[source + ".weight"]
        new[name + ".weight"], new[name + ".bias"] = weight.T if turn and weight.ndim == 2 else weight, old[source + ".bias"]

    copy("start", "body.embeddings.LayerNorm")
    layers = model.body.config.num_hidden_layers
    for n in range(layers):
        for name, source in {"query": "attention.self.query", "key": "attention.self.key",
                             "value": "attention.self.value", "mixed": "attention.output.dense",
                             "norm1": "attention.output.LayerNorm", "wide": "intermediate.dense",
                             "narrow": "output.dense", "norm2": "output.LayerNorm"}.items():
            copy(f"{n}.{name}", f"body.encoder.layer.{n}.{source}")
    copy("labels", "labels")
    small = {}
    for name, value in new.items():
        small[name] = value
        if value.ndim == 2:
            scale = np.maximum(np.abs(value).max(1, keepdims=True), 1e-9) / 127
            small[name], small[name + ".scale"] = np.round(value / scale).astype(np.int8), scale
    OUT.mkdir(exist_ok=True)
    np.savez_compressed(OUT / "weights.npz", **small)
    (OUT / "vocab.txt").write_text((folder / "vocab.txt").read_text(encoding="utf-8").rstrip("\n"), encoding="utf-8")
    settings = {"heads": model.body.config.num_attention_heads, "layers": layers, "sure": SURE, "labels": labels}
    (OUT / "settings.json").write_text(json.dumps(settings, indent=1) + "\n", encoding="utf-8")


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    folder = Path(sys.argv[1])
    pairs = examples(sys.argv[2])
    labels = sorted({label for _, label in pairs} - {ANY_FINE})
    cutter = Network.__new__(Network)  # only its word cutter is needed before there are weights
    cutter.pieces = {p: i for i, p in enumerate((folder / "vocab.txt").read_text(encoding="utf-8").splitlines())}
    print(f"{len(pairs)} examples, {sum(not label.startswith('ok:') for label in labels)} problems")
    save(train(folder, pairs, labels, cutter._ids), labels, folder)


if __name__ == "__main__":
    main()
