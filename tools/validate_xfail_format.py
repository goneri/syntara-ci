#!/usr/bin/env python3
"""Validate the format of the xfail rule files (playwright.md / backend.md).

Each file is a sequence of H1 sections::

    # <heading>

    Action: quarantine
    <optional free-text reason>
    Created: YYYY-MM-DD
    Issue: AAP-XXXXX
    Source: <optional URL>

Headings differ per file kind:

* ``playwright.md``: ``file.spec.ts`` (whole file), or
  ``file.spec.ts: <Describe> > <test name>`` with the describe blocks and
  test name verbatim from the spec source, chained with `` > ``.
  The spec path may include a sub-directory (``workflows/approvals.spec.ts``).
* ``backend.md``: the full pytest node-id,
  e.g. ``tests/e2e/test_foo.py::TestClass::test_bar``.

A malformed heading silently fails to match in the CI fixtures, so the test
keeps hard-failing: this validator is the gate that catches it early.

Field rules:

* ``Action:`` required, exactly once, must be ``quarantine``.
* ``Created:`` required, exactly once, ``YYYY-MM-DD`` (a real date).
* ``Issue:`` optional but strongly encouraged; when present, exactly once,
  a Jira key (``AAP-123`` or ``ANSTRAT-123``), bare or as a Markdown link.
* ``Reason:`` optional free text.
* ``Source:`` optional URL (bare or Markdown link).
* Any other line is free text (reason prose) and is not validated.

With ``--verify``, each rule is additionally checked against the ``devel``
branch of the syntara repository. The file list of that branch is fetched
once from the GitHub trees API (a constant URL), and rule-file headings are
only ever used as lookup keys into that allow-list — content URLs come from
the API response, never from the rule files:

* playwright: the spec must exist under ``frontend/packages/syntara-ui/e2e/``;
  each describe segment must appear as a ``describe(...)`` title in the spec
  source, and the test name as a ``test(...)`` title.
* backend: the test file must exist under ``backend/``, every ``Class``
  segment as a ``class`` definition, and the test name as a ``def test_*``
  function.

A rule that matches no existing test is dead weight: it silently never
applies, so the test keeps hard-failing.
"""

import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = {"playwright": ROOT / "playwright.md", "backend": ROOT / "backend.md"}

SYNTARA_ORG = "syntara-orchestration"
SYNTARA_REPO = "syntara"
SYNTARA_BRANCH = "devel"
# Constant, trusted URLs: never built from rule-file content.
SYNTARA_TREE_API = (
    f"https://api.github.com/repos/{SYNTARA_ORG}/{SYNTARA_REPO}"
    f"/git/trees/{SYNTARA_BRANCH}?recursive=1"
)
SYNTARA_RAW = (
    f"https://raw.githubusercontent.com/{SYNTARA_ORG}/{SYNTARA_REPO}"
    f"/{SYNTARA_BRANCH}/"
)
E2E_PREFIX = "frontend/packages/syntara-ui/e2e/"
BACKEND_PREFIX = "backend/"

JIRA_KEY = r"(?:AAP|ANSTRAT)-\d+"
ISSUE_RE = re.compile(rf"^(?:\[{JIRA_KEY}\]\(https?://\S+\)|{JIRA_KEY})$")
SOURCE_RE = re.compile(r"^(?:\[[^\]]+\]\(https?://\S+\)|https?://\S+)$")
PLAYWRIGHT_SPEC_RE = re.compile(r"^[\w./-]+\.(spec|test)\.(ts|js)$")
BACKEND_NODE_RE = re.compile(r"^[\w./-]+\.py::\w+(?:::\w+)*$")

TEST_TITLE_RE = r"test(?:\.(?:skip|fail|only|fixme|slow))?\(\s*"
DESCRIBE_TITLE_RE = r"(?:test\.)?describe(?:\.\w+)?\(\s*"


def is_valid_date(value):
    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", value)
    if not match:
        return False
    try:
        datetime.date(*(int(g) for g in match.groups()))
    except ValueError:
        return False
    return True


# Body fields we understand: name -> (required, value validator).
FIELDS = {
    "Action": (True, lambda v: v == "quarantine"),
    "Created": (True, is_valid_date),
    "Issue": (False, lambda v: bool(ISSUE_RE.match(v))),
    "Reason": (False, lambda v: True),
    "Source": (False, lambda v: bool(SOURCE_RE.match(v))),
}


def parse_sections(path):
    """Split a rule file into [(heading, lineno, [(lineno, key, value), ...])]."""
    sections = []
    current = None
    for lineno, line in enumerate(path.read_text().split("\n"), start=1):
        if line.startswith("# "):
            current = (line[2:].strip(), lineno, [])
            sections.append(current)
        elif current is not None:
            key, sep, value = line.partition(":")
            if sep and key in FIELDS:
                current[2].append((lineno, key, value.strip()))
    return sections


def split_playwright_heading(heading):
    """Return (spec, title_or_None) or None when the heading is malformed."""
    spec, sep, title = heading.partition(": ")
    if sep and PLAYWRIGHT_SPEC_RE.match(spec) and title.strip():
        return spec, title.strip()
    if not sep and PLAYWRIGHT_SPEC_RE.match(heading):
        return heading, None
    return None


def split_backend_heading(heading):
    """Return (path, ids) or None when the heading is malformed."""
    parts = heading.split("::")
    if len(parts) < 2 or not parts[0].endswith(".py"):
        return None
    return parts[0], parts[1:]


def validate_heading(kind, heading, errors, where):
    """Append heading-format errors to ``errors``; return False on failure."""
    where = f"{where}: heading"
    if kind == "playwright":
        if split_playwright_heading(heading) is None:
            errors.append(
                f"{where}: '{heading}' — expected 'file.spec.ts"
                "[: Describe > test name]'"
            )
            return False
        return True
    if not BACKEND_NODE_RE.match(heading):
        errors.append(
            f"{where}: '{heading}' — expected a pytest node-id like "
            "'tests/e2e/test_foo.py::TestClass::test_bar'"
        )
        return False
    return True


def validate_body(fields, errors, where):
    """Check required/duplicate/empty fields of a section body."""
    seen = {}
    for lineno, key, value in fields:
        at = f"{where}:{lineno}"
        _required, validator = FIELDS[key]
        if key in seen:
            errors.append(f"{at}: duplicate field '{key}'")
            continue
        seen[key] = value
        if not value:
            errors.append(f"{at}: empty value for '{key}'")
            continue
        if not validator(value):
            errors.append(f"{at}: invalid '{key}' value: {value!r}")
    for key, (required, _validator) in FIELDS.items():
        if required and key not in seen:
            errors.append(f"{where}: missing required field '{key}'")


# -- fetching from the syntara repo (devel branch) -----------------------------


def http_get(url, headers=None):
    """GET ``url`` (a trusted constant or a URL from the GitHub API) -> text."""
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=30) as resp:
        return resp.read().decode()


def github_headers():
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def load_devel_files(tree_json=None):
    """Return {path: raw_url} for every file in syntara ``devel``.

    ``tree_json`` lets tests inject a fake trees-API response. Rule-file
    content never enters the URLs: they are built from the (trusted) API
    response, and rule headings are only used as lookup keys.
    """
    if tree_json is None:
        tree_json = http_get(SYNTARA_TREE_API, github_headers())
    data = json.loads(tree_json)
    if data.get("truncated"):
        raise RuntimeError(
            f"syntara {SYNTARA_BRANCH} tree is truncated; too many files "
            "for the GitHub trees API"
        )
    return {
        entry["path"]: SYNTARA_RAW + entry["path"]
        for entry in data.get("tree", [])
        if entry.get("type") == "blob"
    }


def make_url_fetcher():
    """Return fetch(url) -> text | None (None on 404), caching per run."""
    cache = {}

    def fetch(url):
        if url in cache:
            return cache[url]
        try:
            cache[url] = http_get(url)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                cache[url] = None
            else:
                raise
        return cache[url]

    return fetch


# -- verification against the syntara repo (devel branch) ---------------------


def title_in_source(prefix_re, title, source):
    """True when ``title`` appears as the first string arg after ``prefix_re``.

    Playwright titles are quoted with ', " or ` — accept all three.
    """
    for quote in ("'", '"', "`"):
        pattern = prefix_re + quote + re.escape(title) + quote
        if re.search(pattern, source):
            return True
    return False


def verify_playwright(heading, errors, where, devel, fetch):
    spec, title = split_playwright_heading(heading)
    # Lookup key only: the URL comes from the trusted devel file map.
    url = devel.get(E2E_PREFIX + spec)
    if url is None:
        errors.append(
            f"{where}: spec '{spec}' not found in syntara devel "
            f"({E2E_PREFIX + spec})"
        )
        return
    source = fetch(url)
    if source is None:  # deleted between tree listing and fetch: retry later
        errors.append(f"{where}: could not fetch '{spec}' from syntara devel")
        return
    if title is None:  # whole-file rule: the spec existing is enough
        return
    segments = [s.strip() for s in title.split(" > ")]
    *describes, test_name = segments
    for describe in describes:
        if not title_in_source(DESCRIBE_TITLE_RE, describe, source):
            errors.append(
                f"{where}: describe block {describe!r} not found in '{spec}' "
                "(syntara devel)"
            )
    if not title_in_source(TEST_TITLE_RE, test_name, source):
        errors.append(
            f"{where}: test {test_name!r} not found in '{spec}' "
            "(syntara devel)"
        )


def verify_backend(heading, errors, where, devel, fetch):
    path, ids = split_backend_heading(heading)
    # Lookup key only: the URL comes from the trusted devel file map.
    url = devel.get(BACKEND_PREFIX + path)
    if url is None:
        errors.append(
            f"{where}: test file '{path}' not found in syntara devel "
            f"({BACKEND_PREFIX + path})"
        )
        return
    source = fetch(url)
    if source is None:
        errors.append(f"{where}: could not fetch '{path}' from syntara devel")
        return
    *classes, test_name = ids
    for cls in classes:
        if not re.search(rf"\bclass\s+{re.escape(cls)}\b", source):
            errors.append(
                f"{where}: class {cls!r} not found in '{path}' (syntara devel)"
            )
    if not re.search(rf"\bdef\s+{re.escape(test_name)}\s*\(", source):
        errors.append(
            f"{where}: test function {test_name!r} not found in '{path}' "
            "(syntara devel)"
        )
    # sanity: pytest test functions must start with 'test'
    if not test_name.startswith("test"):
        errors.append(
            f"{where}: '{test_name}' is not a test function name (expected "
            "'test_*')"
        )


def validate_file(kind, path, errors, devel=None, fetch=None):
    seen_headings = set()
    for heading, lineno, fields in parse_sections(path):
        where = f"{path.name}:{lineno}"
        if heading in seen_headings:
            errors.append(f"{where}: duplicate section '{heading}'")
        seen_headings.add(heading)
        if not validate_heading(kind, heading, errors, where):
            continue
        validate_body(fields, errors, where)
        if devel is not None and fetch is not None:
            if kind == "playwright":
                verify_playwright(heading, errors, where, devel, fetch)
            else:
                verify_backend(heading, errors, where, devel, fetch)


def resolve_targets(argv):
    """Turn CLI args into [(kind, path)] or None on an unknown target."""
    targets = []
    for arg in argv:
        path = Path(arg)
        if path.suffix == ".md":
            kind = "playwright" if "playwright" in path.stem else "backend"
        else:
            kind = arg
            path = FILES.get(kind)
            if path is None:
                return None
        targets.append((kind, path))
    return targets


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    verify = "--verify" in argv
    argv = [a for a in argv if a != "--verify"]

    targets = resolve_targets(argv or sorted(FILES))
    if targets is None:
        print(f"unknown target '{argv[0]}'", file=sys.stderr)
        return 2

    devel = load_devel_files() if verify else None
    fetch = make_url_fetcher() if verify else None

    errors = []
    for kind, path in targets:
        if not path.exists():
            print(f"{path}: file not found", file=sys.stderr)
            return 2
        validate_file(kind, path, errors, devel, fetch)
    for err in errors:
        print(f"ERROR: {err}")
    total = len(errors)
    print(f"{'FAIL' if total else 'OK'}: {total} error(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
