#!/usr/bin/env python3
"""Convert the Markdown xfail rule files to the YAML format.

This is the Phase-0 bridge of the Markdown -> YAML migration. The ``.md``
files are still the source of truth; ``playwright.yaml`` / ``backend.yaml``
are generated from them so the test consumers can start reading YAML without
a flag day. A CI job (``.github/workflows/xfail-yaml-sync.yml``) runs this
with ``--check`` on every PR so the two representations can never drift.

Markdown section (see ``validate_xfail_format.py`` for the full grammar)::

    # <heading>

    Action: quarantine
    <optional free-text reason prose>
    Created: YYYY-MM-DD
    Issue: AAP-XXXXX
    Source: <optional URL>

becomes one YAML list item::

    - test: <heading>
      action: quarantine
      reason: <prose or explicit Reason: value>   # omitted when absent
      created: "YYYY-MM-DD"
      issue: AAP-XXXXX
      source: <URL>                                # omitted when absent

``created`` is emitted as a quoted string on purpose: an unquoted
``2026-09-11`` is parsed by YAML loaders as a native date object (a
``datetime.date`` in PyYAML, a ``Date`` in js-yaml), which breaks the
string-regex validation and round-trips inconsistently across the two
consumers.
"""

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FILES = {
    "playwright": (ROOT / "playwright.md", ROOT / "playwright.yaml"),
    "backend": (ROOT / "backend.md", ROOT / "backend.yaml"),
}

# Structured fields we lift out of the body (everything else is reason prose).
KNOWN_FIELDS = {"Action", "Created", "Issue", "Reason", "Source"}

HEADER = "# Generated from {md} by tools/md_to_yaml.py — do not edit by hand.\n"


def parse_sections(md_text):
    """Split a rule file into ``[{heading, fields, prose}]`` in file order."""
    sections = []
    current = None
    for line in md_text.split("\n"):
        if line.startswith("# "):
            current = {"heading": line[2:].strip(), "fields": {}, "prose": []}
            sections.append(current)
        elif current is not None:
            key, sep, value = line.partition(":")
            if sep and key in KNOWN_FIELDS:
                current["fields"][key] = value.strip()
            elif line.strip():
                current["prose"].append(line.strip())
    return sections


def section_to_rule(section):
    """Turn a parsed section into an ordered dict for YAML emission."""
    fields = section["fields"]
    rule = {"test": section["heading"]}
    if "Action" in fields:
        rule["action"] = fields["Action"]
    # An explicit ``Reason:`` wins; otherwise fold the free-text prose lines.
    reason = fields.get("Reason") or " ".join(section["prose"]).strip()
    if reason:
        rule["reason"] = reason
    if "Created" in fields:
        rule["created"] = fields["Created"]
    if "Issue" in fields:
        rule["issue"] = fields["Issue"]
    if "Source" in fields:
        rule["source"] = fields["Source"]
    return rule


def render_yaml(md_path):
    """Render the YAML text generated from a single ``.md`` file."""
    sections = parse_sections(md_path.read_text())
    rules = [section_to_rule(s) for s in sections]
    body = yaml.safe_dump(
        rules,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=4096,
    )
    return HEADER.format(md=md_path.name) + body


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    check = "--check" in argv

    drift = []
    for kind, (md_path, yaml_path) in FILES.items():
        if not md_path.exists():
            print(f"{md_path}: file not found", file=sys.stderr)
            return 2
        generated = render_yaml(md_path)
        if check:
            current = yaml_path.read_text() if yaml_path.exists() else None
            if current != generated:
                drift.append((kind, yaml_path))
        else:
            yaml_path.write_text(generated)
            print(f"wrote {yaml_path.name} from {md_path.name}")

    if check and drift:
        for kind, yaml_path in drift:
            print(
                f"ERROR: {yaml_path.name} is out of sync with its .md source. "
                f"Run `python tools/md_to_yaml.py` and commit the result."
            )
        return 1
    if check:
        print("OK: YAML rule files are in sync with their .md sources")
    return 0


if __name__ == "__main__":
    sys.exit(main())
