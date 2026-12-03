"""Reproduce and inspect the synthetic release handoff using standard Python."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build_zipapp import build

SAMPLE = ROOT / "examples" / "synthetic-dashboard.html"


class DashboardReview(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()
        self.targets = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in {"script", "link", "iframe", "img", "object", "embed"} or "src" in attributes:
            raise ValueError(f"Unexpected active element: {tag}")
        if "href" in attributes:
            self.links.add(attributes["href"])
        if "id" in attributes:
            self.targets.add("#" + attributes["id"])


def run(update_sample):
    evidence = []
    with TemporaryDirectory(dir=ROOT) as folder:
        bundle = Path(folder) / "example.pyz"
        duplicate = bundle.with_name("duplicate.pyz")
        build(bundle)
        build(duplicate)
        archive = bundle.read_bytes()
        if archive != duplicate.read_bytes():
            raise ValueError("Zipapp builds differ")
        for args, expected in (
            (["--help"], 0), (["doctor"], 0), (["demo", "--export-topic", "synthetic"], 3),
        ):
            command = [str(Path(sys.executable).resolve()), "-X", "utf8", "-B", str(bundle), *args]
            result = subprocess.run(command, capture_output=True, encoding="utf-8")
            if result.returncode != expected:
                raise RuntimeError(f"Expected {expected}, got {result.returncode}: {result.stderr}")
            evidence.append({"command": command, "exit_code": result.returncode,
                             "excerpt": result.stdout.splitlines()[-2:]})
        topic = bundle.parent / "topics" / "synthetic"
        page, = topic.glob("dashboard-*.html")
        vault, = topic.glob("vault-*")
        html = page.read_text(encoding="utf-8")
        parser = DashboardReview()
        parser.feed(html)
        if parser.links != parser.targets or len(parser.links) != 5:
            raise ValueError("Unexpected dashboard links")
        if "Question coverage: 0/1" not in html or "Structural gate: incomplete" not in html:
            raise ValueError("Synthetic coverage no longer matches the expected outcome")
        notes = {file.stem: file.read_text(encoding="utf-8") for file in vault.glob("*.md")}
        if "Index" not in notes or any("![[" in note for note in notes.values()):
            raise ValueError("Vault index missing or active embed found")
        links = {target for note in notes.values() for target in re.findall(r"\[\[([^\]]+)\]\]", note)}
        if not links or links - notes.keys():
            raise ValueError("Vault links missing or unresolved")
        if update_sample:
            with SAMPLE.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(html)
        elif SAMPLE.read_text(encoding="utf-8") != html:
            raise ValueError("Reviewed sample differs from generated dashboard")
        receipt = {
            "mode": "synthetic",
            "checks": evidence,
            "zipapp_sha256": hashlib.sha256(archive).hexdigest(),
            "dashboard_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
            "dashboard_links": sorted(parser.links),
            "vault_notes": len(notes),
            "reviewer_status": "PASS",
            "cleanup_bytes": sum(p.stat().st_size for p in Path(folder).rglob("*") if p.is_file()),
        }
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-example", action="store_true", help="Create the sample exclusively")
    run(parser.parse_args().write_example)
