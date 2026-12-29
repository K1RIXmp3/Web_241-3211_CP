import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile


EXCLUDED = ".git,.venv,.venv-static,__pycache__,static/uploads"


def invoke(source, module, *args):
    return subprocess.run([sys.executable, "-m", module, *args], cwd=source, check=False).returncode


def quality(source):
    print("Ruff quality gate: syntax, invalid control flow and undefined names", flush=True)
    return invoke(
        source, "ruff", "check", "--isolated", "--ignore-noqa", "--no-cache",
        "--select", "F63,F7,F82", "--extend-exclude", EXCLUDED, "--output-format", "concise", ".",
    )


def security(source):
    print("Bandit security gate: HIGH", flush=True)
    with tempfile.TemporaryDirectory(prefix="mrm-bandit-") as folder:
        path = Path(folder) / "bandit.json"
        status = invoke(
            source, "bandit", "--quiet", "--recursive", "--ignore-nosec",
            "--severity-level", "high", "--exclude", EXCLUDED,
            "--format", "json", "--output", str(path), ".",
        )
        if status not in (0, 1) or not path.is_file():
            print(f"Bandit failed to produce a usable report (exit {status})", file=sys.stderr)
            return 2
        report = json.loads(path.read_text(encoding="utf-8"))

    for error in report["errors"]:
        print(f"Bandit could not analyze {error['filename']}: {error['reason']}", file=sys.stderr)
    for finding in report["results"]:
        print(f"{finding['filename']}:{finding['line_number']} "
              f"{finding['test_id']} {finding['issue_severity']} {finding['test_name']}")
    counts = report["metrics"]["_totals"]
    print("Bandit totals: " + ", ".join(
        f"{level}={counts[f'SEVERITY.{level}']}" for level in ("HIGH", "MEDIUM", "LOW")
    ))
    if report["errors"]:
        return 2
    return status or int(bool(report["results"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("analyzer", choices=("quality", "security"))
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    source = args.source.resolve()
    if not (source / "app.py").is_file():
        parser.error(f"Missing app.py in {source}")
    check = quality if args.analyzer == "quality" else security
    raise SystemExit(check(source))
