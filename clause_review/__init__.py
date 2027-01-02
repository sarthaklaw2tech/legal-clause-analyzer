"""Have a language model read each clause next to the law that matters for it.

The model never gets to name a law by itself. It is given entries from law_library/ and may only
point to one of those, and it must copy the words it objects to. An answer that fails either check
is not shown as a finding. No lawyer has checked what it says.

    local.py    a free model on this computer, run by Ollama. Nothing leaves the computer.
    online.py   Claude, over the internet, with the user's own key. The contract is sent to Anthropic.
"""
from .review import NotReady, Stopped, check_answer, to_finding

__all__ = ["NotReady", "Stopped", "check_answer", "to_finding"]
