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

* playwright: the spec must exist under ``frontend/packages/syntara-ui/e2e/``
  and must contain a ``test(...)`` with the rule's title, nested inside
  describe blocks matching the rule's describe chain (the chain must be an
  exact match, or a trailing part of the test's actual chain — a heading may
  drop leading describes). Matching a describe and a test that live in
  different blocks is not accepted.
* backend: the test file must exist under ``backend/`` and be parseable;
  the node-id's classes must nest into each other and the test function
  must be defined inside the innermost class (verified with ``ast``).

A rule that matches no existing test is dead weight: it silently never
applies, so the test keeps hard-failing.
"""

import ast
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

DESCRIBE_CALL_RE = re.compile(r"(?:test\.)?describe(?:\.\w+)?\(\s*(['\"`])")
TEST_CALL_RE = re.compile(
    r"\btest(?:\.(?:skip|fail|only|fixme|slow))?\(\s*(['\"`])"
)
ARROW_BODY_RE = re.compile(r"=>\s*\{")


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


def blank_code(source):
    """Blank out comments and string contents, preserving offsets.

    Structural scans (call sites, brace matching) run on the result; string
    *titles* are read from the original source at the same offsets.
    """
    out = list(source)
    i, n = 0, len(source)
    while i < n:
        c = source[i]
        if c in "'\"`":
            i += 1
            while i < n:
                ch = source[i]
                if ch == "\\":
                    out[i] = " "
                    if i + 1 < n and source[i + 1] != "\n":
                        out[i + 1] = " "
                    i += 2
                    continue
                if ch == c:
                    i += 1
                    break
                if ch != "\n":
                    out[i] = " "
                i += 1
            continue
        if source.startswith("//", i):
            while i < n and source[i] != "\n":
                out[i] = " "
                i += 1
            continue
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            end = n if end == -1 else end + 2
            for k in range(i, end):
                if source[k] != "\n":
                    out[k] = " "
            i = end
            continue
        i += 1
    return "".join(out)


def read_string_literal(source, quote_pos):
    """Read the string literal starting at ``source[quote_pos]`` -> (text, end)."""
    quote = source[quote_pos]
    out = []
    i = quote_pos + 1
    n = len(source)
    while i < n:
        c = source[i]
        if c == "\\" and i + 1 < n:
            out.append(source[i : i + 2])
            i += 2
            continue
        if c == quote:
            return "".join(out), i + 1
        out.append(c)
        i += 1
    return "".join(out), n


def match_brace(blank, open_pos):
    """Index of the brace closing ``blank[open_pos]`` (assumed ``{``)."""
    depth = 0
    for i in range(open_pos, len(blank)):
        if blank[i] == "{":
            depth += 1
        elif blank[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(blank) - 1


def parse_playwright_titles(source):
    """Return [(test_title, [describe, ...])] for every test in the spec.

    The describe chain is the real nesting: describes whose callback body
    braces contain the test call, outermost first. A heading may legitimately
    drop leading describes, so matching later accepts a chain suffix.
    """
    blank = blank_code(source)
    call_starts = sorted(
        [m.start() for m in DESCRIBE_CALL_RE.finditer(blank)]
        + [m.start() for m in TEST_CALL_RE.finditer(blank)]
    )

    describes = []  # (title, body_open, body_close)
    for m in DESCRIBE_CALL_RE.finditer(blank):
        title, title_end = read_string_literal(source, m.end() - 1)
        # the body's opening brace must come before the next call site,
        # otherwise this match belonged to a nested call
        window_end = next(
            (p for p in call_starts if p > m.start()), len(blank)
        )
        window = blank[title_end:window_end]
        arrow = ARROW_BODY_RE.search(window)
        if arrow:
            body_open = title_end + arrow.end() - 1
        else:
            fallback = window.find("{")
            if fallback == -1:
                continue  # describe without a body we can locate
            body_open = title_end + fallback
        describes.append((title, body_open, match_brace(blank, body_open)))
    describes.sort(key=lambda d: d[1])

    tests = []
    for m in TEST_CALL_RE.finditer(blank):
        title, _end = read_string_literal(source, m.end() - 1)
        pos = m.start()
        chain = [d[0] for d in describes if d[1] < pos < d[2]]
        tests.append((title, chain))
    return tests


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

    tests = parse_playwright_titles(source)
    matches = [chain for name, chain in tests if name == test_name]
    if not matches:
        errors.append(
            f"{where}: test {test_name!r} not found in '{spec}' "
            "(syntara devel)"
        )
        return
    for chain in matches:
        # exact nesting, or the rule dropped leading describes
        if chain == describes or chain[len(chain) - len(describes):] == describes:
            return
    actual = list(dict.fromkeys(" > ".join(chain) for chain in matches))
    errors.append(
        f"{where}: test {test_name!r} exists in '{spec}' but not under "
        f"describe path {' > '.join(describes)!r} (syntara devel); actual "
        f"path(s): {'; '.join(repr(a) for a in actual)}"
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
    try:
        module = ast.parse(source)
    except SyntaxError:
        errors.append(f"{where}: could not parse '{path}' (syntara devel)")
        return
    scope = module
    # walk the node-id's classes, each nested in the previous one
    for cls in ids[:-1]:
        children = [
            node
            for node in scope.body
            if isinstance(node, ast.ClassDef) and node.name == cls
        ]
        if len(children) != 1:
            errors.append(
                f"{where}: class {cls!r} not found in the enclosing scope "
                f"of '{path}' (syntara devel)"
            )
            return
        scope = children[0]
    test_name = ids[-1]
    funcs = [
        node
        for node in scope.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == test_name
    ]
    if not funcs:
        scope_name = "module" if scope is module else repr(ids[-2])
        errors.append(
            f"{where}: test function {test_name!r} not found in {scope_name} "
            f"of '{path}' (syntara devel)"
        )
        return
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
