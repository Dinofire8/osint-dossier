"""
Standalone assert-based tests for modules.tools.run_auto_scan and its helpers.
Run directly: python3 tests/test_run_auto_scan.py
(This repo has no pytest dependency — tests are plain scripts by convention.)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules import tools as tools_mod


def test_snapshot_counts_all_tracked_lists_and_facts():
    meta = {
        "emails": [{"email": "a@x.com"}],
        "breaches": [],
        "social": [{"platform": "GitHub"}, {"platform": "Twitter"}],
        "domains": [],
        "notes": [{"date": "?", "content": "x"}],
        "facts": {"DOB": "1990-01-01", "Age": "34"},
    }
    snap = tools_mod._snapshot(meta)
    assert snap == {
        "emails": 1, "breaches": 0, "social": 2,
        "domains": 0, "notes": 1, "facts": 2,
    }, f"unexpected snapshot: {snap}"
    print("PASS: test_snapshot_counts_all_tracked_lists_and_facts")


def test_diff_summary_reports_new_items():
    before = {"emails": 1, "breaches": 0, "social": 2, "domains": 0, "notes": 1, "facts": 2}
    after  = {"emails": 1, "breaches": 1, "social": 4, "domains": 0, "notes": 1, "facts": 2}
    msg = tools_mod._diff_summary(before, after)
    assert "1 new breach" in msg, msg
    assert "2 new social profiles" in msg, msg
    assert "email" not in msg.replace("new social profiles", ""), \
        "should not mention emails when count is unchanged"
    print("PASS: test_diff_summary_reports_new_items")


def test_diff_summary_no_new_findings():
    snap = {"emails": 1, "breaches": 0, "social": 2, "domains": 0, "notes": 1, "facts": 2}
    msg = tools_mod._diff_summary(snap, dict(snap))
    assert msg == "no new findings", msg
    print("PASS: test_diff_summary_no_new_findings")


def _make_meta(**overrides):
    meta = {
        "name": "Test Person", "type": "person", "facts": {},
        "emails": [], "domains": [], "social": [], "breaches": [],
        "notes": [], "relationships": [], "aliases": [], "addresses": [],
        "vehicles": [], "timeline": [],
    }
    meta.update(overrides)
    return meta


def test_run_auto_scan_uses_known_email_and_skips_missing_categories():
    import modules.markdown as markdown_mod

    calls = []
    write_calls = []

    def fake_mosint(target_name, email, meta):
        calls.append(("mosint", email))
        meta.setdefault("breaches", []).append({"name": "TestBreach", "source": "fake"})
        return meta

    def fake_h8mail(target_name, email, meta):
        calls.append(("h8mail", email))
        return meta  # no new findings

    def fake_write_all_files(target_name, meta):
        write_calls.append(target_name)

    orig_mosint, orig_h8mail = tools_mod.run_mosint, tools_mod.run_h8mail
    orig_which = tools_mod.shutil.which
    orig_check_tor = tools_mod._check_tor
    orig_write_all_files = markdown_mod.write_all_files
    tools_mod.run_mosint = fake_mosint
    tools_mod.run_h8mail = fake_h8mail
    # "onionsearch" included here (alongside mosint/h8mail) so the onionsearch
    # branch reaches the _check_tor() check below instead of short-circuiting
    # on "not installed" first.
    tools_mod.shutil.which = lambda name: "/usr/bin/fake" if name in ("mosint", "h8mail", "onionsearch") else None
    tools_mod._check_tor = lambda: False
    markdown_mod.write_all_files = fake_write_all_files
    try:
        meta = _make_meta(emails=[{"email": "known@x.com", "source": "manual"}])
        meta, results = tools_mod.run_auto_scan(
            "test-person", meta,
            extra_email="", extra_username="", extra_phone="",
        )
        by_tool = {(r["tool"], r["identifier"]): r for r in results}

        assert calls == [("mosint", "known@x.com"), ("h8mail", "known@x.com")], calls
        assert by_tool[("mosint", "known@x.com")]["status"] == "ok"
        assert "1 new breach" in by_tool[("mosint", "known@x.com")]["message"]
        assert by_tool[("h8mail", "known@x.com")]["status"] == "ok"
        assert by_tool[("h8mail", "known@x.com")]["message"] == "no new findings"

        sherlock_skip = by_tool[("sherlock", "-")]
        assert sherlock_skip["status"] == "skipped"
        assert "no username" in sherlock_skip["message"].lower()

        phoneintel_skip = by_tool[("phoneintel", "-")]
        assert phoneintel_skip["status"] == "skipped"
        assert "no phone" in phoneintel_skip["message"].lower()

        onion = by_tool[("onionsearch", "Test Person")]
        assert onion["status"] == "skipped"
        assert "tor" in onion["message"].lower()

        assert len(meta["breaches"]) == 1
        # write_all_files must run once per attempted call (mosint, h8mail) —
        # not once per skipped tool (sherlock/phoneintel/onionsearch were all skipped)
        assert write_calls == ["test-person", "test-person"], write_calls
    finally:
        tools_mod.run_mosint = orig_mosint
        tools_mod.run_h8mail = orig_h8mail
        tools_mod.shutil.which = orig_which
        tools_mod._check_tor = orig_check_tor
        markdown_mod.write_all_files = orig_write_all_files
    print("PASS: test_run_auto_scan_uses_known_email_and_skips_missing_categories")


def test_run_auto_scan_appends_extra_identifiers_to_meta():
    import modules.markdown as markdown_mod

    def passthrough(target_name, ident, meta):
        return meta

    orig_mosint  = tools_mod.run_mosint
    orig_h8mail  = tools_mod.run_h8mail
    orig_sherlock = tools_mod.run_sherlock
    orig_which   = tools_mod.shutil.which
    orig_write_all_files = markdown_mod.write_all_files
    tools_mod.run_mosint   = passthrough
    tools_mod.run_h8mail   = passthrough
    tools_mod.run_sherlock = passthrough
    tools_mod.shutil.which = lambda name: None  # nothing "installed" — isolates append-to-meta behavior
    markdown_mod.write_all_files = lambda *a, **k: None
    try:
        meta = _make_meta()
        meta, results = tools_mod.run_auto_scan(
            "test-person", meta,
            extra_email="new@x.com", extra_username="newhandle", extra_phone="+12025551234",
        )
        assert any(e["email"] == "new@x.com" for e in meta["emails"]), meta["emails"]
        assert any(a["alias"] == "newhandle" for a in meta["aliases"]), meta["aliases"]
        assert meta["facts"].get("Phone") == "+12025551234", meta["facts"]
    finally:
        tools_mod.run_mosint   = orig_mosint
        tools_mod.run_h8mail   = orig_h8mail
        tools_mod.run_sherlock = orig_sherlock
        tools_mod.shutil.which = orig_which
        markdown_mod.write_all_files = orig_write_all_files
    print("PASS: test_run_auto_scan_appends_extra_identifiers_to_meta")


def test_run_auto_scan_continues_after_tool_error():
    import modules.markdown as markdown_mod

    def raises(target_name, email, meta):
        raise RuntimeError("boom")

    def fake_h8mail(target_name, email, meta):
        meta.setdefault("breaches", []).append({"name": "B", "source": "fake"})
        return meta

    orig_mosint = tools_mod.run_mosint
    orig_h8mail = tools_mod.run_h8mail
    orig_which  = tools_mod.shutil.which
    orig_write_all_files = markdown_mod.write_all_files
    tools_mod.run_mosint = raises
    tools_mod.run_h8mail = fake_h8mail
    tools_mod.shutil.which = lambda name: "/usr/bin/fake" if name in ("mosint", "h8mail") else None
    markdown_mod.write_all_files = lambda *a, **k: None
    try:
        meta = _make_meta(emails=[{"email": "known@x.com", "source": "manual"}])
        meta, results = tools_mod.run_auto_scan("test-person", meta)
        by_tool = {(r["tool"], r["identifier"]): r for r in results}
        assert by_tool[("mosint", "known@x.com")]["status"] == "error"
        assert "boom" in by_tool[("mosint", "known@x.com")]["message"]
        # h8mail must still have run despite mosint raising
        assert by_tool[("h8mail", "known@x.com")]["status"] == "ok"
        assert len(meta["breaches"]) == 1
    finally:
        tools_mod.run_mosint = orig_mosint
        tools_mod.run_h8mail = orig_h8mail
        tools_mod.shutil.which = orig_which
        markdown_mod.write_all_files = orig_write_all_files
    print("PASS: test_run_auto_scan_continues_after_tool_error")


if __name__ == "__main__":
    test_snapshot_counts_all_tracked_lists_and_facts()
    test_diff_summary_reports_new_items()
    test_diff_summary_no_new_findings()
    test_run_auto_scan_uses_known_email_and_skips_missing_categories()
    test_run_auto_scan_appends_extra_identifiers_to_meta()
    test_run_auto_scan_continues_after_tool_error()
    print("\nAll snapshot/diff tests passed.")
