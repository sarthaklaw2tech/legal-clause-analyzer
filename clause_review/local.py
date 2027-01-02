"""Read clauses with a free model on this computer, through Ollama (https://ollama.com)."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from law_library import load

from .review import (LONGEST, PICK, SECOND_LOOK, SECOND_SCHEMA, TASK, NotReady, Stopped, about, as_list, check_answer,
                     index, laws_for, pick_schema, schema, settle)

ADDRESS = "http://127.0.0.1:11434"      # always this computer, whatever OLLAMA_HOST says
MODELS = {"gemma4:e4b": "It is Gemma 4 E4B by Google, a download of 6 to 10 GB. It needs about 8 GB of free memory."}
MODEL = "gemma4:e4b"
# A system proxy must never see a clause.
_open = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
INSTALL = "Install Ollama from https://ollama.com/download and open it. Then press “Look again”."


def _ask(path, body=None, timeout=10):
    data = None if body is None else json.dumps(body).encode()
    return _open(urllib.request.Request(ADDRESS + path, data, {"Content-Type": "application/json"}), timeout=timeout)


def state():
    """{"running": is Ollama open, "models": which usable models it has}"""
    try:
        with _ask("/api/tags", timeout=3) as r:
            names = [m["name"] for m in json.load(r)["models"]]
    except (OSError, ValueError, KeyError):
        return {"running": False, "models": []}
    return {"running": True, "models": [m for m in MODELS if m in names]}


def download(model):
    """Yield (bytes done, bytes in all) while Ollama downloads the model."""
    if model not in MODELS:
        raise NotReady("That model is not on the list.")
    try:
        with _ask("/api/pull", {"model": model, "stream": True}, timeout=600) as r:
            for line in r:
                step = json.loads(line)
                if "error" in step:
                    raise NotReady(f"Ollama could not download the model: {step['error']}")
                yield step.get("completed", 0), step.get("total", 0)
    except urllib.error.URLError:
        raise NotReady("Ollama is not open. " + INSTALL) from None


def read_clause(name, text, facts, model=MODEL):
    """Returns what check_answer returns. A small model objects too easily, so it looks twice at each objection."""
    if model not in MODELS:
        raise Stopped("That model is not on the list.")
    first, chosen = laws_for(name, text, facts)
    clause = f"CLAUSE: {name}\n{text[:LONGEST]}"
    # Each question is kept short, because this model reads all of it again every time.
    possible = {p.id: p for p in load() if p.possible(facts)}
    picked = (_chat(model, pick_schema(possible), f"{PICK}\n\nINDEX\n{index(facts)}", clause) or {}).get("laws") or []
    allowed = {p.id: p for p in [*first, *(possible[i] for i in picked if i in possible), *chosen]}
    checked = check_answer(_chat(model, schema(allowed), f"{TASK}\n\nABOUT THE CONTRACT\n{about(facts)}",
                                 f"LAWS\n{as_list(allowed.values())}\n\n{clause}"), text, allowed)
    if checked["verdict"] not in ("violation", "risk"):
        return checked
    again = _chat(model, SECOND_SCHEMA, SECOND_LOOK,
                  f"LAW\n{as_list([checked['law']])}\n\n{clause}\n\nWORDS OBJECTED TO: {checked['words']}\nOBJECTION: {checked['reason']}")
    return settle(checked, (again or {}).get("result"))


def _chat(model, form, task, question):
    """The model's answer as a dict, or None if it is not in the form that was asked for."""
    body = {"model": model, "stream": False, "think": False, "format": form, "keep_alive": "10m",
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 900},
            "messages": [{"role": "system", "content": task}, {"role": "user", "content": question}]}
    try:
        with _ask("/api/chat", body, timeout=900) as r:
            content = json.load(r)["message"]["content"]
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise Stopped(f"The model {model} is not on this computer yet. Download it first.") from None
        raise Stopped(f"Ollama could not read the clause ({_reason(error)}). The model may need more memory than "
                      "this computer has free. Close other programs and try again.") from None
    except (OSError, ValueError, KeyError):
        raise Stopped("Ollama stopped answering. " + INSTALL) from None
    try:
        answer = json.loads(content)
    except ValueError:
        return None
    return answer if isinstance(answer, dict) else None


def _reason(error):
    try:
        return str(json.load(error)["error"])[:200]
    except (ValueError, KeyError, TypeError, OSError):
        return f"error {error.code}"
