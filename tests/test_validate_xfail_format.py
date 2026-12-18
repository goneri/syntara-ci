import json

from tools.validate_xfail_format import (
    is_valid_date,
    load_devel_files,
    main,
    parse_sections,
    split_playwright_heading,
    validate_body,
    validate_file,
    verify_backend,
    verify_playwright,
)


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    return path


# -- helpers ------------------------------------------------------------------


def test_is_valid_date():
    assert is_valid_date("2026-12-18")
    assert not is_valid_date("2026-13-01")  # month 13
    assert not is_valid_date("18-12-2026")
    assert not is_valid_date("2026-12-18T10:00")
    assert not is_valid_date("not-a-date")


def test_split_playwright_heading():
    assert split_playwright_heading("login.spec.ts") == ("login.spec.ts", None)
    assert split_playwright_heading("login.spec.ts: form > submit") == (
        "login.spec.ts",
        "form > submit",
    )
    assert split_playwright_heading(
        "workflows/approvals.spec.ts: Approval > ok @pr-check"
    ) == ("workflows/approvals.spec.ts", "Approval > ok @pr-check")
    assert split_playwright_heading("login.spec.ts:") is None  # empty title
    assert split_playwright_heading("login.spec.js") == ("login.spec.js", None)
    assert split_playwright_heading("login.spec.ts extra") is None
    assert split_playwright_heading("not a heading") is None


def test_parse_sections(tmp_path):
    path = write(
        tmp_path,
        "playwright.md",
        "# a.spec.ts: one\n\nAction: quarantine\nCreated: 2026-01-01\n"
        "Issue: AAP-1\n\n# b.spec.ts: two\n\nAction: quarantine\n\n",
    )
    sections = parse_sections(path)
    assert [s[0] for s in sections] == ["a.spec.ts: one", "b.spec.ts: two"]
    assert [(k, v) for _ln, k, v in sections[0][2]] == [
        ("Action", "quarantine"),
        ("Created", "2026-01-01"),
        ("Issue", "AAP-1"),
    ]


# -- validate_body ------------------------------------------------------------


def test_valid_body():
    errors = []
    validate_body(
        [(3, "Action", "quarantine"), (4, "Created", "2026-12-18"),
         (5, "Issue", "AAP-106630"),
         (6, "Source", "https://github.com/example/run")],
        errors,
        "playwright.md:1",
    )
    assert errors == []


def test_body_markdown_link_issue_rejected():
    """The Issue field must be a bare Jira key, not a Markdown link."""
    errors = []
    validate_body(
        [(3, "Action", "quarantine"), (4, "Created", "2026-12-18"),
         (5, "Issue", "[AAP-106630](https://redhat.atlassian.net/browse/AAP-106630)")],
        errors,
        "playwright.md:1",
    )
    assert any("invalid 'Issue'" in e for e in errors)


def test_body_missing_required_fields():
    errors = []
    validate_body([(3, "Action", "quarantine")], errors, "playwright.md:1")
    assert any("missing required field 'Created'" in e for e in errors)
    assert any("missing required field 'Issue'" in e for e in errors)


def test_body_bad_action_and_duplicate():
    errors = []
    validate_body(
        [(3, "Action", "skip"), (4, "Action", "quarantine"),
         (5, "Created", "2026-12-18"), (6, "Issue", "AAP-1")],
        errors,
        "playwright.md:1",
    )
    assert any("invalid 'Action'" in e for e in errors)
    assert any("duplicate field 'Action'" in e for e in errors)


def test_body_bad_issue_and_source():
    errors = []
    validate_body(
        [(3, "Action", "quarantine"), (4, "Created", "2026-02-30"),
         (5, "Issue", "GH-123"), (6, "Source", "not a url")],
        errors,
        "playwright.md:1",
    )
    assert any("invalid 'Created'" in e for e in errors)  # Feb 30
    assert any("invalid 'Issue'" in e for e in errors)
    assert any("invalid 'Source'" in e for e in errors)


# -- verification against syntara devel ---------------------------------------

PW_SPEC = """import { test } from './fixtures'

// a comment with a { brace } that must not confuse the parser
test.describe('Approval Flow', () => {
  test('user searches, views, and deletes a workflow', async ({ app }) => {})
})

test.describe.serial('Retry from failure', () => {
  test.skip('legacy test', async ({ app }) => {})
})

test('top level test', async ({ app }) => {})
"""

PY_TEST = """class TestParallelBranches:
    def test_three_parallel_branches_all_complete(self):
        pass

    def helper(self):
        pass


def test_basic_prompt_completion():
    pass
"""

RAW = "https://raw.githubusercontent.com/syntara-orchestration/syntara/devel/"


def make_devel(entries):
    """Build a fake (path -> raw URL) map plus the fetcher backing it."""
    devel = {path: RAW + path for path in entries}
    return devel


def make_fetcher(content_by_url):
    return lambda url: content_by_url.get(url)


def test_load_devel_files_from_fake_tree():
    tree = {
        "truncated": False,
        "tree": [
            {"path": "frontend/packages/syntara-ui/e2e/workflows.spec.ts", "type": "blob"},
            {"path": "backend/tests/e2e/test_foo.py", "type": "blob"},
            {"path": "backend/src/some/dir", "type": "tree"},
        ],
    }
    devel = load_devel_files(tree_json=json.dumps(tree))
    assert devel == {
        "frontend/packages/syntara-ui/e2e/workflows.spec.ts": RAW + "frontend/packages/syntara-ui/e2e/workflows.spec.ts",
        "backend/tests/e2e/test_foo.py": RAW + "backend/tests/e2e/test_foo.py",
    }


def test_load_devel_files_truncated_raises():
    try:
        load_devel_files(tree_json=json.dumps({"truncated": True, "tree": []}))
    except RuntimeError as exc:
        assert "truncated" in str(exc)
    else:
        raise AssertionError("expected RuntimeError")


def test_verify_playwright_ok():
    errors = []
    spec_path = "frontend/packages/syntara-ui/e2e/workflows.spec.ts"
    verify_playwright(
        "workflows.spec.ts: Approval Flow > user searches, views, and deletes a workflow",
        errors,
        "playwright.md:1",
        make_devel([spec_path]),
        make_fetcher({RAW + spec_path: PW_SPEC}),
    )
    assert errors == []


def test_verify_playwright_whole_file_ok():
    errors = []
    spec_path = "frontend/packages/syntara-ui/e2e/workflows.spec.ts"
    verify_playwright(
        "workflows.spec.ts", errors, "playwright.md:1",
        make_devel([spec_path]), make_fetcher({RAW + spec_path: PW_SPEC}),
    )
    assert errors == []


def test_verify_playwright_skipped_and_serial_variants():
    errors = []
    spec_path = "frontend/packages/syntara-ui/e2e/workflows.spec.ts"
    verify_playwright(
        "workflows.spec.ts: Retry from failure > legacy test",
        errors,
        "playwright.md:1",
        make_devel([spec_path]),
        make_fetcher({RAW + spec_path: PW_SPEC}),
    )
    assert errors == []


def test_verify_playwright_missing_spec():
    errors = []
    verify_playwright("ghost.spec.ts: thing", errors, "playwright.md:1", {}, lambda url: None)
    assert len(errors) == 1
    assert "not found in syntara devel" in errors[0]


def test_verify_playwright_wrong_describe_path_rejected():
    """A describe and a test from different blocks must not satisfy a rule."""
    errors = []
    spec_path = "frontend/packages/syntara-ui/e2e/workflows.spec.ts"
    verify_playwright(
        "workflows.spec.ts: Retry from failure > user searches, views, and deletes a workflow",
        errors,
        "playwright.md:1",
        make_devel([spec_path]),
        make_fetcher({RAW + spec_path: PW_SPEC}),
    )
    assert len(errors) == 1
    assert "not under describe path" in errors[0]
    assert "Approval Flow" in errors[0]  # the actual chain is reported


def test_verify_playwright_dropped_leading_describe_accepted():
    """A heading may drop leading describes (trailing-segment match)."""
    errors = []
    spec_path = "frontend/packages/syntara-ui/e2e/workflows.spec.ts"
    verify_playwright(
        "workflows.spec.ts: user searches, views, and deletes a workflow",
        errors,
        "playwright.md:1",
        make_devel([spec_path]),
        make_fetcher({RAW + spec_path: PW_SPEC}),
    )
    assert errors == []


def test_verify_playwright_missing_test():
    errors = []
    spec_path = "frontend/packages/syntara-ui/e2e/workflows.spec.ts"
    verify_playwright(
        "workflows.spec.ts: Approval Flow > no such test",
        errors,
        "playwright.md:1",
        make_devel([spec_path]),
        make_fetcher({RAW + spec_path: PW_SPEC}),
    )
    assert len(errors) == 1
    assert "not found in" in errors[0]


def test_verify_backend_ok():
    errors = []
    test_path = "backend/tests/e2e/workflows/test_foo.py"
    fetcher = make_fetcher({RAW + test_path: PY_TEST})
    devel = make_devel([test_path])
    verify_backend(
        "tests/e2e/workflows/test_foo.py::TestParallelBranches::"
        "test_three_parallel_branches_all_complete",
        errors,
        "backend.md:1",
        devel,
        fetcher,
    )
    verify_backend(
        "tests/e2e/workflows/test_foo.py::test_basic_prompt_completion",
        errors,
        "backend.md:5",
        devel,
        fetcher,
    )
    assert errors == []


def test_verify_backend_class_scope_enforced():
    """A test function outside the named class must not satisfy the node-id."""
    errors = []
    test_path = "backend/tests/e2e/workflows/test_foo.py"
    devel = make_devel([test_path])
    fetcher = make_fetcher({RAW + test_path: PY_TEST})
    verify_backend(
        "tests/e2e/workflows/test_foo.py::TestParallelBranches::"
        "test_basic_prompt_completion",
        errors,
        "backend.md:1",
        devel,
        fetcher,
    )
    assert len(errors) == 1
    assert "not found in 'TestParallelBranches'" in errors[0]


def test_verify_backend_unknown_class():
    errors = []
    test_path = "backend/tests/e2e/workflows/test_foo.py"
    verify_backend(
        "tests/e2e/workflows/test_foo.py::NoClass::test_basic_prompt_completion",
        errors,
        "backend.md:1",
        make_devel([test_path]),
        make_fetcher({RAW + test_path: PY_TEST}),
    )
    assert len(errors) == 1
    assert "class 'NoClass' not found" in errors[0]


def test_verify_backend_not_a_test_function():
    errors = []
    test_path = "backend/tests/e2e/workflows/test_foo.py"
    verify_backend(
        "tests/e2e/workflows/test_foo.py::TestParallelBranches::helper",
        errors,
        "backend.md:1",
        make_devel([test_path]),
        make_fetcher({RAW + test_path: PY_TEST}),
    )
    assert len(errors) == 1
    assert "not a test function name" in errors[0]


def test_validate_file_with_verification(tmp_path):
    path = write(
        tmp_path,
        "playwright.md",
        "# workflows.spec.ts: Approval Flow > user searches, views, and deletes a workflow\n\n"
        "Action: quarantine\nCreated: 2026-12-18\nIssue: AAP-1\n",
    )
    spec_path = "frontend/packages/syntara-ui/e2e/workflows.spec.ts"
    errors = []
    validate_file(
        "playwright",
        path,
        errors,
        make_devel([spec_path]),
        make_fetcher({RAW + spec_path: PW_SPEC}),
    )
    assert errors == []


# -- main ---------------------------------------------------------------------


def test_main_ok_exit_zero(tmp_path, capsys):
    path = write(
        tmp_path,
        "playwright.md",
        "# a.spec.ts: one\n\nAction: quarantine\nCreated: 2026-12-18\nIssue: AAP-1\n",
    )
    assert main([str(path)]) == 0
    assert "OK: 0 error(s)" in capsys.readouterr().out


def test_main_errors_exit_one(tmp_path, capsys):
    path = write(
        tmp_path,
        "playwright.md",
        "# bad heading\n\nAction: quarantine\nCreated: 2026-12-18\nIssue: AAP-1\n",
    )
    assert main([str(path)]) == 1
    out = capsys.readouterr().out
    assert "ERROR:" in out
    assert "FAIL: 1 error(s)" in out
