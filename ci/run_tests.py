import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree


REQUIREMENTS = {f"FR-{i:02d}" for i in range(1, 15)}
MINIMUM = 6


def record_functional_coverage(junit, destination):
    covered = set()
    for test in ElementTree.parse(junit).iter("testcase"):
        if any(test.find(kind) is not None for kind in ("failure", "error", "skipped")):
            continue
        for prop in test.findall("properties/property"):
            if prop.get("name") == "requirements":
                covered.update(prop.attrib["value"].split(","))
    if covered - REQUIREMENTS:
        raise ValueError(f"Unknown requirement IDs: {sorted(covered - REQUIREMENTS)}")
    count = len(covered)
    percentage = 100 * count / len(REQUIREMENTS)
    payload = {"covered": sorted(covered), "total": len(REQUIREMENTS), "percent": round(percentage, 2)}
    destination.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Functional requirements: {count}/{len(REQUIREMENTS)} = {percentage:.2f}%")
    print("Verified IDs: " + ", ".join(sorted(covered)))
    return count


def run(source, suite, destination):
    destination.mkdir(parents=True, exist_ok=True)
    junit = destination / "junit.xml"
    coverage = destination / "coverage.xml"
    functional = destination / "functional-coverage.json"
    for file in (junit, coverage, functional):
        file.unlink(missing_ok=True)

    with tempfile.TemporaryDirectory(prefix="mrm-lab7-") as temp:
        sandbox = Path(temp).resolve()
        for name in ("app.py", "schema.sql", "schema.postgresql.sql"):
            shutil.copyfile(source / name, sandbox / name)
        shutil.copytree(source / "templates", sandbox / "templates")
        shutil.copytree(suite, sandbox / "tests", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        env = {
            key: value for key, value in os.environ.items()
            if not key.startswith(("PYTEST_", "PG")) and key not in {"DATABASE_URL", "SECRET_KEY"}
        }
        env.update({
            "PYTHONPATH": str(sandbox),
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "MRM_TEST_SANDBOX": str(sandbox),
        })
        backend = "PostgreSQL" if env.get("MRM_TEST_PG_DSN") else "SQLite"
        print(f"Backend: {backend}; source snapshot: {source.name}", flush=True)
        status = subprocess.run(
            [sys.executable, "-m", "pytest", "-p", "pytest_cov.plugin", "-q", "-rA",
             "--cov=app", "--cov-branch", "--cov-report=term", f"--cov-report=xml:{coverage}",
             f"--junitxml={junit}"],
            cwd=sandbox, env=env, check=False,
        ).returncode
    if not junit.is_file():
        return status or 2
    count = record_functional_coverage(junit, functional)
    if status == 0 and count < MINIMUM:
        print(f"Expected at least {MINIMUM} functional requirements", file=sys.stderr)
        return 1
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path.cwd())
    parser.add_argument("--suite", type=Path, default=Path(__file__).resolve().parents[1] / "tests")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.source.resolve(), args.suite.resolve(), args.output.resolve()))
