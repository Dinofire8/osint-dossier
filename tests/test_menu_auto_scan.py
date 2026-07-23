"""
Standalone assert-based tests for the "Run complete auto-scan" menu wiring.
Run directly: python3 tests/test_menu_auto_scan.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules import menus as menus_mod


def _make_meta(**overrides):
    meta = {
        "name": "Test Person", "type": "person", "facts": {},
        "emails": [], "domains": [], "social": [], "breaches": [],
        "notes": [], "relationships": [], "aliases": [], "addresses": [],
        "vehicles": [], "timeline": [],
    }
    meta.update(overrides)
    return meta


def test_menu_target_detail_lists_autoscan_first():
    import inspect
    src = inspect.getsource(menus_mod.menu_target_detail)
    identity_pos = src.index('"identity"')
    autoscan_pos = src.index('"autoscan"')
    assert autoscan_pos < identity_pos, \
        "autoscan choice must be listed before identity in menu_target_detail"
    print("PASS: test_menu_target_detail_lists_autoscan_first")


def test_menu_auto_scan_prompts_for_gaps_and_calls_run_auto_scan():
    ask_calls = []
    ask_responses = iter(["added@x.com", "", "+12025551234"])  # email, username, phone

    def fake_ask(prompt, default=""):
        ask_calls.append(prompt)
        return next(ask_responses, "")

    scan_calls = []

    def fake_run_auto_scan(target_name, meta, extra_email="", extra_username="", extra_phone=""):
        scan_calls.append((target_name, extra_email, extra_username, extra_phone))
        meta.setdefault("breaches", []).append({"name": "X", "source": "fake"})
        results = [
            {"tool": "mosint", "identifier": "added@x.com", "status": "ok", "message": "1 new breach"},
            {"tool": "phoneintel", "identifier": "+12025551234", "status": "ok", "message": "no new findings"},
        ]
        return meta, results

    def fake_generate_dossier_pdf(target_name, meta):
        return Path(f"/tmp/{target_name}.pdf")

    orig_ask = menus_mod._ask
    menus_mod._ask = fake_ask
    import modules.tools as tools_mod
    orig_run_auto_scan = tools_mod.run_auto_scan
    tools_mod.run_auto_scan = fake_run_auto_scan
    import modules.report as report_mod
    orig_generate_pdf = report_mod.generate_dossier_pdf
    report_mod.generate_dossier_pdf = fake_generate_dossier_pdf
    try:
        meta = _make_meta()
        result_meta = menus_mod._menu_auto_scan("test-person", meta)

        assert scan_calls == [("test-person", "added@x.com", "", "+12025551234")], scan_calls
        assert len(result_meta["breaches"]) == 1
    finally:
        menus_mod._ask = orig_ask
        tools_mod.run_auto_scan = orig_run_auto_scan
        report_mod.generate_dossier_pdf = orig_generate_pdf
    print("PASS: test_menu_auto_scan_prompts_for_gaps_and_calls_run_auto_scan")


def test_menu_auto_scan_skips_phone_prompt_when_already_known():
    ask_calls = []
    ask_responses = iter(["", ""])  # email, username (no phone prompt expected)

    def fake_ask(prompt, default=""):
        ask_calls.append(prompt)
        return next(ask_responses, "")

    def fake_run_auto_scan(target_name, meta, extra_email="", extra_username="", extra_phone=""):
        return meta, []

    def fake_generate_dossier_pdf(target_name, meta):
        return Path(f"/tmp/{target_name}.pdf")

    orig_ask = menus_mod._ask
    menus_mod._ask = fake_ask
    import modules.tools as tools_mod
    orig_run_auto_scan = tools_mod.run_auto_scan
    tools_mod.run_auto_scan = fake_run_auto_scan
    import modules.report as report_mod
    orig_generate_pdf = report_mod.generate_dossier_pdf
    report_mod.generate_dossier_pdf = fake_generate_dossier_pdf
    try:
        meta = _make_meta(facts={"Phone": "+19995551234"})
        menus_mod._menu_auto_scan("test-person", meta)
        assert len(ask_calls) == 2, \
            f"expected exactly 2 _ask calls (email, username) when phone is already known, got {len(ask_calls)}: {ask_calls}"
    finally:
        menus_mod._ask = orig_ask
        tools_mod.run_auto_scan = orig_run_auto_scan
        report_mod.generate_dossier_pdf = orig_generate_pdf
    print("PASS: test_menu_auto_scan_skips_phone_prompt_when_already_known")


if __name__ == "__main__":
    test_menu_target_detail_lists_autoscan_first()
    test_menu_auto_scan_prompts_for_gaps_and_calls_run_auto_scan()
    test_menu_auto_scan_skips_phone_prompt_when_already_known()
    print("\nAll menu auto-scan tests passed.")
