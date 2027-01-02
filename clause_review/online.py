"""Read clauses with Claude, over the internet, with the user's own key.

The whole contract is sent to Anthropic, and Anthropic charges the key's owner. The key is used for
the request and is never written to a file or a log.
"""
from __future__ import annotations

import importlib.util
import json

from law_library import load

from .review import LONGEST, TASK, Stopped, about, as_list, check_answer, schema

# model: (what to call it, dollars for a million tokens in, out, and read again from the cache)
MODELS = {"claude-opus-5-6": ("Claude Opus 5.6, the most careful", 4.0, 20.0, 0.20),
          "claude-sonnet-5-6": ("Claude Sonnet 5.6, about half the price", 2.0, 10.0, 0.10)}
MODEL = "claude-opus-5-6"
ADDRESS = "https://api.anthropic.com"     # always the real service, whatever ANTHROPIC_BASE_URL says
ANSWER = 900            # tokens that one clause takes to think about and answer (a guess for the estimate)
NEEDS = ("The online AI needs Python 3.10 or newer and could not be set up here. Close this program, install a newer Python, "
         "delete the .venv folder next to start.py, and start it again. The other two ways work now.")


def available():
    return importlib.util.find_spec("anthropic") is not None      # importing it here would hold the page up


def estimate(parts, model=MODEL):
    """About what reading these clauses costs, in US dollars. parts: [(name, text)]"""
    _, into, out, again = MODELS[model]
    laws = sum(len(p.says) + len(p.name) + 30 for p in load()) + len(TASK)
    shared = (laws + sum(len(text) for _, text in parts)) / 3.2     # characters in a token, on the safe side
    return (shared * into * 1.25 + len(parts) * (shared * again + 150 * into + ANSWER * out)) / 1e6


def read_clause(index, parts, facts, key, model=MODEL):
    """Check parts[index]. Every clause of a contract gives the same start of the request, so the
    service charges much less for it from the second clause on."""
    if model not in MODELS:
        raise Stopped("That model is not on the list.")
    if not key:
        raise Stopped("Type your Anthropic API key first.")
    if not available():
        raise Stopped(NEEDS)
    import anthropic

    allowed = {p.id: p for p in load() if p.possible(facts)}
    whole = "\n\n".join(f"<part name={json.dumps(name, ensure_ascii=False)}>\n{text[:LONGEST]}\n</part>" for name, text in parts)
    name, text = parts[index]
    try:
        with anthropic.Anthropic(api_key=key, base_url=ADDRESS, max_retries=3, timeout=300) as client:
            answer = client.beta.messages.create(
                model=model, max_tokens=16000,
                betas=["server-side-fallback-2026-07-01"], fallbacks="default",   # another Claude model answers if this one declines
                output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema()}},
                system=[{"type": "text", "text": f"{TASK}\n\nLAWS\n{as_list(allowed.values())}"},
                        {"type": "text", "text": f"ABOUT THE CONTRACT\n{about(facts)}\n\nTHE WHOLE CONTRACT\n{whole}",
                         "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": f"Check only this part, in the light of the rest of the contract: {name}"}])
    except anthropic.AuthenticationError:
        raise Stopped("Anthropic did not accept the key. Check that you copied all of it.") from None
    except anthropic.PermissionDeniedError:
        raise Stopped("This key may not use that model. Choose the other model, or check the key's settings at Anthropic.") from None
    except anthropic.NotFoundError:
        raise Stopped("Anthropic does not offer that model to this key. Choose the other model.") from None
    except anthropic.RateLimitError:
        raise Stopped("Anthropic is limiting this key for now. Wait a minute and go on.") from None
    except anthropic.APIStatusError as error:
        said = error.body.get("error", {}).get("message", "") if isinstance(error.body, dict) else ""
        raise Stopped(f"Anthropic refused the request (error {error.status_code}). {str(said)[:300]}".strip()) from None
    except anthropic.APIConnectionError:
        raise Stopped("Anthropic could not be reached. Check the internet connection.") from None
    if answer.stop_reason != "end_turn":
        return check_answer(None, text, allowed)
    try:
        said = json.loads("".join(block.text for block in answer.content if block.type == "text"))
    except ValueError:
        said = None
    return check_answer(said, text, allowed)
