"""Open the contract upload page. The first run also installs what it needs.

    python start.py
"""
import os
import subprocess
import sys
import venv
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV = HERE / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
NEEDS = HERE / "contract_reader" / "requirements.txt"
EXTRA = HERE / "meaning_reader" / "requirements.txt"  # the page also works without this
ONLINE = HERE / "clause_review" / "requirements.txt"  # only for the online AI
DONE = ENV / "installed.txt"  # what was installed, so that a changed list is installed again


def main():
    if sys.version_info < (3, 9):
        sys.exit("This needs Python 3.9 or later. Install it from https://www.python.org/downloads/")
    wanted = "".join(file.read_text(encoding="utf-8") for file in (NEEDS, EXTRA, ONLINE))
    if not PYTHON.exists() or not DONE.exists() or DONE.read_text(encoding="utf-8") != wanted:
        print("Setting up for the first time. This needs the internet and can take a few minutes.", flush=True)
        try:
            venv.create(ENV, with_pip=True, clear=True)
            _install(NEEDS)
        except (OSError, subprocess.CalledProcessError) as error:
            sys.exit(f"Setup did not finish: {error}\nCheck the internet connection and try again.")
        try:
            _install(EXTRA, "--only-binary", ":all:")  # building it needs tools that few computers have
        except (OSError, subprocess.CalledProcessError):
            print("The everyday-wording reader could not be installed, so only the rules will run. "
                  "To try again, delete the .venv folder and start again.", flush=True)
        try:
            _install(ONLINE, "--only-binary", ":all:")
        except (OSError, subprocess.CalledProcessError):
            print("The online AI could not be installed. Everything else works. "
                  "To try again, delete the .venv folder and start again.", flush=True)
        DONE.write_text(wanted, encoding="utf-8")
    try:
        return subprocess.run([str(PYTHON), "-m", "compliance_report.web", *sys.argv[1:]], cwd=HERE).returncode
    except KeyboardInterrupt:
        return 0


def _install(needs, *options):
    subprocess.run([str(PYTHON), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                    *options, "-r", str(needs)], check=True)


if __name__ == "__main__":
    sys.exit(main())
