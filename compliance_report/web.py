"""The upload page. It runs on this computer only.

    python -m compliance_report.web

The contract stays in memory while it is checked. It is never written to disk or logged.
It leaves this computer only if the user chooses the online AI, types a key for it, and
then presses the button that sends the contract (see clause_review/online.py).
"""
from __future__ import annotations

import argparse
import base64
import datetime
import json
import os
import sys
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

from clause_review import NotReady, local, online
from contract_reader import ContractReadError
from contract_reader.reader import read_contract_bytes
from rulebook.engine import FACTS

from .build import Part, add_answer, build_report
from .facts import LABELS, SAMPLES, needed, show
from .layout import NAME, _depends, _rates, law, review_note
from .writers import report_bytes

HOST = "127.0.0.1"
PORT = 8750
MAX_BYTES = 30 * 1024 * 1024
ALWAYS_ASKED = ("agreement_type", "state")
PAGE = Path(__file__).with_name("page")
SAMPLE_FOLDER = PAGE.parents[1] / "samples"
FILES = {"/": ("index.html", "text/html"), "/page.css": ("page.css", "text/css"),
         "/page.js": ("page.js", "text/javascript")}
# The browser itself refuses to send anything from this page to another site.
SECURITY = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                               "img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


class BadRequest(Exception):
    """The message is shown to the user."""


def questions(facts):
    """The questions to show, given the answers so far."""
    wanted = [f for f in LABELS if f in ALWAYS_ASKED or f in needed(facts)]
    return [{"fact": f, "label": LABELS[f][0], "question": LABELS[f][1],
             "options": [{"value": v, "label": _option(v)} for v in FACTS[f]]} for f in wanted]


def _option(value):
    text = show(value)
    return text[:1].upper() + text[1:]


def samples():
    """The made-up contracts that a visitor can try, with the position of each right answer."""
    return [{"file": name, "label": _option(facts["agreement_type"]),
             "answers": {f: str(FACTS[f].index(v)) for f, v in facts.items()}}
            for name, facts in SAMPLES.items() if (SAMPLE_FOLDER / name).exists()]


def check(data, name, facts):
    """Check one contract and return everything the page shows, with the Word report inside."""
    report = build_report(read_contract_bytes(data, name), facts)
    return {
        "title": report.title,
        "source": report.source,
        "as_of": f"{report.as_of.day} {report.as_of:%B %Y}",
        "reviewed": report.reviewed,
        "rule_count": report.rule_count,
        "violations_confirmed": report.violations_confirmed,
        "meaning_reader": report.meaning_reader,
        "facts": [{"label": LABELS[f][0], "answer": _option(report.facts[f])} for f in LABELS if f in report.facts],
        "facts_missing": [{"label": LABELS[f][0], "rules": len(report.facts_needed[f])}
                          for f in LABELS if f in report.facts_needed],
        "reading_notes": report.reading_notes,
        "parts": [{"name": p.name, "text": p.text, "is_clause": p.is_clause, "status": p.status, "readable": p.readable,
                   "findings": [_finding(f) for f in p.findings],
                   "laws": [{"name": v.name, "title": v.title, "says": v.says, "url": v.url, "from": v.in_force_from}
                            for v in p.laws]} for p in report.parts],
        "online_cost": {m: round(online.estimate([(p.name, p.text) for p in report.parts if p.readable], m), 2)
                        for m in online.MODELS},
        "missing": [_finding(f) for f in report.missing],
        "manual": [{**_finding(f), "rates": _rates(report.facts, f["rates"]) if f.get("rates") else ""}
                   for f in report.manual],
        "report_name": Path(name).stem + "-report.docx",
        "report": base64.b64encode(report_bytes(report)).decode("ascii"),
    }


def ai_state():
    """Which AI can be used now."""
    here = local.state()
    return {"local": {**here, "model": local.MODEL, "about": local.MODELS[local.MODEL], "download": dict(_download)},
            "online": {"available": online.available(), "needs": online.NEEDS,
                       "models": [{"id": m, "label": about[0]} for m, about in online.MODELS.items()]}}


_download = {"state": "none", "done": 0, "total": 0, "error": ""}  # the free model, while it is on its way
_one_at_a_time = threading.Lock()


def start_download():
    with _one_at_a_time:
        if _download["state"] != "running":
            _download.update(state="running", done=0, total=0, error="")
            threading.Thread(target=_fetch_model, daemon=True).start()


def _fetch_model():
    try:
        for done, total in local.download(local.MODEL):
            if total > _download["total"] * 0.9:    # the small files that come last would reset the bar
                _download.update(done=done, total=total)
        _download["state"] = "done"
    except (NotReady, OSError, ValueError) as error:
        _download.update(state="failed", error=str(error) if isinstance(error, NotReady) else "The download stopped. Try again.")


def read_with_ai(asked, facts):
    """Have the chosen AI read one part. asked: {"engine", "index", "parts": [[name, text], ...], "model", "key"}"""
    try:
        parts = [(str(name), str(text)) for name, text in asked["parts"]]
        name, text = parts[asked["index"]]
        engine = asked["engine"]
    except (KeyError, TypeError, ValueError, IndexError):
        raise BadRequest("The page sent something unexpected. Reload it and try again.") from None
    if engine == "online":
        answer = online.read_clause(asked["index"], parts, facts, str(asked.get("key") or "").strip(), asked.get("model"))
    else:
        answer = local.read_clause(name, text, facts)
    answer = {**answer, "law": answer["law"].id if answer["law"] else ""}
    part = Part(name, text)
    finding = add_answer(part, answer, facts, datetime.date.today())
    return {"answer": answer, "finding": _finding({**finding, "where": name}) if finding else None}


def report_with_ai(body, name, facts):
    """The Word report again, with what the AI said. The body is one line of JSON and then the contract."""
    line, _, data = body.partition(b"\n")
    try:
        said = json.loads(line)
        answers, who = said["answers"], str(said["who"])[:100]
    except (KeyError, TypeError, ValueError):
        raise BadRequest("The page sent something unexpected. Reload it and try again.") from None
    report = build_report(read_contract_bytes(data, name), facts)
    for part, answer in zip(report.parts, answers):
        if answer:
            add_answer(part, answer, facts, report.as_of)
    report.ai = who
    return {"report": base64.b64encode(report_bytes(report)).decode("ascii")}


def _finding(f):
    return {
        "found_by": f.get("found_by", "rule"),
        "verdict": f["verdict"], "severity": f["severity"], "law": law(f), "finding": f["finding"],
        "reason": f["reason"], "suggestion": f.get("suggestion", ""),
        "applies": f["applies"], "looks_for": f["looks_for"],
        "only_if": " ".join(text for _, text in _depends(f)),
        "where": f.get("where", ""), "quote": f.get("quote", ""), "passage": f.get("passage", ""),
        "evidence": f["evidence"],
        "notes": f["assumptions"], "rule": review_note(f),
        "sources": [{"name": s["name"], "url": s.get("url") or ""} for s in f["sources"]],
    }


class Handler(BaseHTTPRequestHandler):
    unread = 0  # bytes of the uploaded file that are still on their way

    def do_GET(self):
        if not self._is_local():
            return
        if self.path == "/samples":
            return self._json(200, samples())
        if self.path.startswith("/samples/") and self.path[9:] in SAMPLES:
            return self._send(200, (SAMPLE_FOLDER / self.path[9:]).read_bytes(), "application/octet-stream")
        if self.path == "/ai":
            return self._json(200, ai_state())
        if self.path not in FILES:
            return self._send(404, b"Not found", "text/plain")
        name, kind = FILES[self.path]
        self._send(200, (PAGE / name).read_bytes(), kind)

    def do_POST(self):
        length = self.headers.get("Content-Length", "")
        self.unread = int(length) if length.isdigit() else 0
        if not self._is_local():
            return
        try:
            if self.path == "/questions":
                result = questions(self._facts())
            elif self.path == "/check":
                result = check(self._body(), self._file_name(), self._facts())
            elif self.path == "/report":
                result = report_with_ai(self._body(), self._file_name(), self._facts())
            elif self.path == "/ai/read":
                result = read_with_ai(self._said(), self._facts())
            elif self.path == "/ai/download":
                start_download()
                result = ai_state()
            else:
                return self._send(404, b"Not found", "text/plain")
        except (ContractReadError, BadRequest, NotReady) as error:
            return self._json(422, {"error": str(error)})
        except Exception:
            # Only the place in the code is printed. The error itself could quote the contract.
            print("The check failed at:", *traceback.format_tb(sys.exc_info()[2]), sep="\n", file=sys.stderr)
            return self._json(500, {"error": "Something in this file stopped the check, so there is no result. "
                                             "Save the contract again as a new .docx file and try that."})
        self._json(200, result)

    def _is_local(self):
        """Refuse other websites. They could otherwise reach this page through the user's browser."""
        here = {f"{host}:{self.server.server_port}" for host in (HOST, "localhost")}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") in here and (origin is None or origin.partition("://")[2] in here):
            return True
        self._send(403, b"This page only answers on this computer.", "text/plain")
        return False

    def _file_name(self):
        return PurePosixPath(unquote(self.headers.get("X-File-Name", "")).replace("\\", "/")).name or "contract"

    def _said(self):
        try:
            return json.loads(self._body())
        except ValueError:
            raise BadRequest("The page sent something unexpected. Reload it and try again.") from None

    def _facts(self):
        try:
            facts = json.loads(unquote(self.headers["X-Facts"]))
            ok = all(f in FACTS and any(v is a or (isinstance(v, str) and v == a) for a in FACTS[f])
                     for f, v in facts.items())
        except (TypeError, ValueError, AttributeError):
            ok = False
        if not ok:
            raise BadRequest("The answers could not be read. Reload the page and try again.")
        return facts

    def _body(self):
        if self.unread > MAX_BYTES:
            raise BadRequest(f"This file is larger than {MAX_BYTES // 1024 ** 2} MB. Save a smaller copy and try again.")
        data = self.rfile.read(self.unread)
        self.unread = 0
        if not data:
            raise BadRequest("This file is empty. Choose another file.")
        return data

    def _json(self, status, value):
        self._send(status, json.dumps(value).encode("utf-8"), "application/json")

    def _skip_the_rest(self):
        """Take in a refused file without using it. If the connection closes with part of the
        file unread, the browser can lose the answer, above all on Windows."""
        left = min(self.unread, 10 * MAX_BYTES)
        self.unread = 0
        try:
            self.connection.settimeout(5)
            while left > 0:
                piece = self.rfile.read(min(left, 65536))
                if not piece:
                    break
                left -= len(piece)
        except OSError:
            pass  # the sender stopped, so there is nothing more to wait for
        finally:
            self.connection.settimeout(None)

    def _send(self, status, body, kind):
        if self.unread:
            self._skip_the_rest()
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for name, value in SECURITY.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        """Keep no record of what was checked."""


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows this would let two copies share one port


def make_server(port=PORT):
    """Use the usual port, or any free one if that is taken."""
    try:
        return Server((HOST, port), Handler)
    except OSError:
        return Server((HOST, 0), Handler)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m compliance_report.web",
                                     description="Open the contract upload page. It runs on this computer only.")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = parser.parse_args(argv)
    server = make_server(args.port)
    address = f"http://{HOST}:{server.server_port}/"
    print(f"{NAME} is running at {address}\n"
          "Keep this window open while you use it. Close it, or press Ctrl+C, to stop.", flush=True)
    if not args.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
