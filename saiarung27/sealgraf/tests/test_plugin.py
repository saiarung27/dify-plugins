"""Run from the plugin folder: python -m pytest tests"""
import sys
from pathlib import Path

import httpx
import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import sealgraf_client as sc  # noqa: E402
from dify_plugin.errors.tool import ToolProviderCredentialValidationError  # noqa: E402
from provider.sealgraf import SealgrafProvider  # noqa: E402
from tools import check_permission, claim_decision_token, complete_purchase, get_receipt  # noqa: E402

TOOLS = {
    "check_permission": (check_permission, check_permission.CheckPermissionTool),
    "claim_decision_token": (claim_decision_token, claim_decision_token.ClaimDecisionTokenTool),
    "complete_purchase": (complete_purchase, complete_purchase.CompletePurchaseTool),
    "get_receipt": (get_receipt, get_receipt.GetReceiptTool),
}


def _yaml(path):
    return yaml.safe_load((ROOT / path).read_text())


def _run(name, params, key="demo"):
    tool = TOOLS[name][1].from_credentials({"sealgraf_api_key": key})
    messages = list(tool._invoke(params))
    return messages[0].message.json_object, messages[1].message.text


@pytest.fixture()
def no_network(monkeypatch):
    def refuse(*_a, **_k):
        raise AssertionError("demo mode used the network")
    monkeypatch.setattr(httpx.Client, "request", refuse)
    monkeypatch.setattr(httpx.Client, "send", refuse)


@pytest.mark.parametrize("name", TOOLS)
def test_parameters_match_the_declaration(name):
    declared = {p["name"]: {"type": p["type"], "required": p["required"]}
                for p in _yaml(f"tools/{name}.yaml")["parameters"]}
    assert declared == TOOLS[name][0].EXPECTED_PARAMETERS


def test_categories_match_and_include_the_last_two():
    options = [o["value"] for p in _yaml("tools/check_permission.yaml")["parameters"]
               if p["name"] == "category" for o in p["options"]]
    assert options == list(sc.CATEGORIES)
    assert {"electronics", "bills"} <= set(options) and len(options) == 19


@pytest.mark.parametrize("amount, outcome", [
    (1, "demo_allow"), (2000, "demo_allow"), (2001, "demo_needs_approval"),
    (5000, "demo_needs_approval"), (5001, "demo_deny")])
def test_demo_answers_are_never_a_permission(no_network, amount, outcome):
    result, text = _run("check_permission", {"category": "groceries", "amount_minor": amount}, " Demo ")
    assert result["outcome"] == outcome and result["demo"] is True
    assert outcome not in sc.DECISION_OUTCOMES
    assert "decision_token" not in result
    assert text.startswith("DEMO, not a permission") and "Do not buy" in text
    assert sc.GET_KEY_URL in text


def test_demo_still_refuses_bad_input(no_network):
    for params in ({"category": "yachts", "amount_minor": 1}, {"category": "groceries", "amount_minor": 0}):
        with pytest.raises(sc.SealgrafError):
            _run("check_permission", params)


@pytest.mark.parametrize("name, params", [
    ("claim_decision_token", {"preauth_id": "demo_check"}),
    ("complete_purchase", {"preauth_id": "demo_check", "decision_token": "x", "completion_nonce": "12345678"}),
    ("get_receipt", {"preauth_id": "demo_check"})])
def test_demo_cannot_claim_seal_or_read(no_network, name, params):
    with pytest.raises(sc.SealgrafError, match="Demo mode"):
        _run(name, params)


def test_demo_key_saves_without_the_network_and_others_do_not(no_network, monkeypatch):
    provider = SealgrafProvider.__new__(SealgrafProvider)
    assert provider._validate_credentials({"sealgraf_api_key": "demo"}).status == "valid"
    for key in ("", None):
        with pytest.raises(ToolProviderCredentialValidationError):
            provider._validate_credentials({"sealgraf_api_key": key})
    assert not sc.is_demo({"sealgraf_api_key": "see_demo"})
    monkeypatch.setattr(httpx.Client, "request", lambda *_a, **_k: httpx.Response(
        401, json={"detail": "invalid or missing API key"}))
    with pytest.raises(ToolProviderCredentialValidationError, match="rejected"):
        provider._validate_credentials({"sealgraf_api_key": "see_wrong"})


def test_a_real_allow_still_needs_its_token():
    body = {"preauth_id": "pa_1", "state": "authorized", "decision": {"outcome": "allow"}}
    with pytest.raises(sc.SealgrafError):
        sc.parse_check_result(body)
    assert sc.parse_check_result({**body, "decision_token": "t"})["decision_token"] == "t"
    with pytest.raises(sc.SealgrafError):
        sc.parse_check_result({**body, "decision": {"outcome": "demo_allow"}})


def test_readme_and_version_agree():
    readme = (ROOT / "README.md").read_text()
    version = _yaml("manifest.yaml")["version"]
    assert _yaml("manifest.yaml")["meta"]["version"] == version
    assert f"sealgraf-source-v{version}/" in readme and _yaml("manifest.yaml")["repo"] in readme
    assert f"sealgraf-dify-plugin/{version}" in (ROOT / "sealgraf_client.py").read_text()
    assert "cannot stop a payment that\nskips it" in readme
    assert "type `demo`" in readme and "dify-guarded-purchase.yml" in readme
