"""A small language model (BERT, 12 layers) written with numpy alone.

It turns a sentence into one probability for each label it was trained on. The weights
are in model/weights.npz. See README.md for where they come from.
"""
import json
import math
import os
import unicodedata

# numpy's own threads stall for minutes when two contracts are checked at once.
# One thread is as fast for a model this small. This must come before numpy loads.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np  # noqa: E402

MAX_PIECES = 256


class Network:
    def __init__(self, folder):
        settings = json.loads((folder / "settings.json").read_text(encoding="utf-8"))
        self.labels, self.heads, self.layers = settings["labels"], settings["heads"], settings["layers"]
        self.pieces = {p: i for i, p in enumerate((folder / "vocab.txt").read_text(encoding="utf-8").split("\n"))}
        with np.load(folder / "weights.npz", allow_pickle=False) as file:
            # Large tables are stored as whole numbers from -127 to 127, with one scale for each row.
            self.w = {n: file[n].astype(np.float32) * file[n + ".scale"] if n + ".scale" in file else
                      file[n].astype(np.float32) for n in file.files if not n.endswith(".scale")}

    def probabilities(self, sentence):
        w = self.w
        ids = self._ids(sentence)
        x = w["word"][ids] + w["position"][:len(ids)]
        x = _norm(x, w, "start")
        size = x.shape[1] // self.heads
        for n in range(self.layers):
            q, k, v = (self._dense(x, f"{n}.{part}").reshape(len(ids), self.heads, size).transpose(1, 0, 2)
                       for part in ("query", "key", "value"))
            attention = _softmax(q @ k.transpose(0, 2, 1) / math.sqrt(size))
            mixed = (attention @ v).transpose(1, 0, 2).reshape(len(ids), -1)
            x = _norm(x + self._dense(mixed, f"{n}.mixed"), w, f"{n}.norm1")
            x = _norm(x + self._dense(_gelu(self._dense(x, f"{n}.wide")), f"{n}.narrow"), w, f"{n}.norm2")
        whole = np.concatenate([x[0], x.mean(0)])
        return _softmax(self._dense(whole, "labels"))

    def _dense(self, x, name):
        return x @ self.w[name + ".weight"] + self.w[name + ".bias"]

    def _ids(self, text):
        """Cut the text into the word pieces that the model knows."""
        ids = []
        for word in _words(text):
            start, found = 0, []
            while start < len(word):
                for end in range(len(word), start, -1):
                    piece = self.pieces.get(("##" if start else "") + word[start:end])
                    if piece is not None:
                        break
                else:
                    found = [self.pieces["[UNK]"]]
                    break
                found.append(piece)
                start = end
            ids += found
        return [self.pieces["[CLS]"], *ids[:MAX_PIECES - 2], self.pieces["[SEP]"]]


def _words(text):
    words, word = [], ""
    for c in unicodedata.normalize("NFD", text.lower()):
        kind = unicodedata.category(c)
        if kind == "Mn" or (kind[0] == "C" and not c.isspace()):
            continue
        mark = kind[0] == "P" or (c.isascii() and not c.isalnum() and not c.isspace())
        if mark or c.isspace():
            words += [word] if word else []
            words += [c] if mark else []
            word = ""
        else:
            word += c
    return words + ([word] if word else [])


def _norm(x, w, name):
    spread = np.sqrt(x.var(-1, keepdims=True) + 1e-12)
    return (x - x.mean(-1, keepdims=True)) / spread * w[name + ".weight"] + w[name + ".bias"]


def _softmax(x):
    e = np.exp(x - x.max(-1, keepdims=True))
    return e / e.sum(-1, keepdims=True)


# x times the normal distribution function, as the model was trained with. numpy has no erf,
# so this uses formula 7.1.26 of Abramowitz and Stegun, which is right to 0.00000015.
def _gelu(x):
    z = np.abs(x) / math.sqrt(2)
    t = 1 / (1 + 0.3275911 * z)
    tail = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))))
    erf = np.sign(x) * (1 - tail * np.exp(-z * z))
    return x * (1 + erf) / 2
