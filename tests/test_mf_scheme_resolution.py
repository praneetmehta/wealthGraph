import re

import pytest

from app.services import mf_scheme_resolution as mfs


def test_strip_plan_terms_removes_direct_and_growth():
    core = mfs._strip_plan_terms("HDFC Short Term Debt Fund Direct Plan Growth")
    assert core == "HDFC Short Term Debt Fund"
    assert "direct" not in core.lower()
    assert "growth" not in core.lower()


def test_scheme_query_variants_use_core_identity_and_plan_qualified():
    name = "Edelweiss Recently Listed IPO Fund Direct Growth"
    variants = mfs._scheme_query_variants(name)
    assert variants[0] == "Edelweiss Recently Listed IPO Fund Direct Growth"
    assert "Edelweiss Recently Listed IPO Fund" in variants
    assert any("direct growth" in v.lower() for v in variants)


def test_scheme_query_variants_strips_fund_word():
    name = "Motilal Oswal ELSS Tax Saver Fund Direct Growth"
    variants = mfs._scheme_query_variants(name)
    assert variants[0] == "Motilal Oswal ELSS Tax Saver Fund Direct Growth"
    assert "Motilal Oswal ELSS Tax Saver Fund" in variants
    assert "Motilal Oswal ELSS Tax Saver" in variants


def test_scheme_query_variants_expands_fof_and_offshore():
    name = "Motilal Oswal Nasdaq 100 FOF Direct Growth"
    variants = mfs._scheme_query_variants(name)
    assert any("Fund of Fund" in v for v in variants)
    assert any("direct growth" in v.lower() for v in variants)

    offshore = "Edelweiss Greater China Equity Offshore Fund Direct Growth"
    normalized = mfs._normalize_fund_text(offshore)
    assert "Off-shore" in normalized


def test_score_prefers_direct_growth_over_idcw():
    query = "HDFC Short Term Debt Fund Direct Plan Growth"
    growth = mfs._score_scheme(
        query,
        "HDFC Short Term  Debt Fund - Growth Option - Direct Plan",
    )
    idcw = mfs._score_scheme(
        query,
        "HDFC Short Term  Debt Fund - Normal IDCW - Direct Plan",
    )
    assert growth > idcw


def test_score_rejects_regular_growth_when_direct_growth_requested():
    query = "HSBC Small Cap Fund Direct Growth"
    regular_growth = mfs._score_scheme(query, "HSBC Small Cap Fund - Growth")
    direct_growth = mfs._score_scheme(
        query,
        "HSBC Small Cap Equity Fund - Growth Direct",
    )
    assert not mfs._plan_requirements_met(
        mfs._extract_plan_preferences(query),
        "HSBC Small Cap Fund - Growth",
    )
    assert direct_growth > regular_growth


@pytest.mark.asyncio
async def test_resolve_hsbc_small_cap_direct_growth(monkeypatch):
    async def fake_search(query: str, *, limit: int = 12):
        if query == "HSBC Small Cap Fund Direct Growth":
            return [
                {
                    "scheme_code": "120069",
                    "scheme_name": "HSBC Small Cap Equity Fund - Growth Direct",
                },
                {
                    "scheme_code": "120077",
                    "scheme_name": "HSBC - Small Cap Fund - Growth Direct",
                },
                {
                    "scheme_code": "151130",
                    "scheme_name": "HSBC Small Cap Fund - Direct Growth",
                },
            ]
        if query == "HSBC Small Cap Fund":
            return [
                {
                    "scheme_code": "108097",
                    "scheme_name": "HSBC Small Cap Fund - Growth",
                },
                {
                    "scheme_code": "120069",
                    "scheme_name": "HSBC Small Cap Equity Fund - Growth Direct",
                },
            ]
        return []

    monkeypatch.setattr(mfs.AmfiSchemeClient, "search_schemes", fake_search)
    mfs._SCHEME_CACHE.clear()

    code, display, source, confidence = await mfs.resolve_scheme_identifier(
        "HSBC Small Cap Fund Direct Growth",
    )
    assert code == "120069"
    assert source == "resolved_scheme"
    assert confidence >= 0.7


@pytest.mark.asyncio
async def test_resolve_motilal_nasdaq_fof_name(monkeypatch):
    async def fake_search(query: str, *, limit: int = 12):
        if "Fund of Fund" in query and "Direct Growth" in query:
            return [{
                "scheme_code": "145552",
                "scheme_name": "Motilal Oswal Nasdaq 100 Fund of Fund- Direct Plan Growth",
            }]
        if "Fund of Fund" in query or query == "Motilal Oswal Nasdaq":
            return [{
                "scheme_code": "145552",
                "scheme_name": "Motilal Oswal Nasdaq 100 Fund of Fund- Direct Plan Growth",
            }]
        return []

    monkeypatch.setattr(mfs.AmfiSchemeClient, "search_schemes", fake_search)
    mfs._SCHEME_CACHE.clear()

    code, display, source, confidence = await mfs.resolve_scheme_identifier(
        "Motilal Oswal Nasdaq 100 FOF Direct Growth",
    )
    assert code == "145552"
    assert source == "resolved_scheme"
    assert confidence >= 0.7


@pytest.mark.asyncio
async def test_resolve_edelweiss_greater_china_offshore(monkeypatch):
    async def fake_search(query: str, *, limit: int = 12):
        if "Offshore" in query and "Off-shore" not in query:
            return []
        if "Off-shore" in query or query == "Edelweiss Greater China":
            return [
                {
                    "scheme_code": "140243",
                    "scheme_name": "Edelweiss Greater China Equity Off-shore Fund - Direct Plan - Growth Option",
                },
                {
                    "scheme_code": "140242",
                    "scheme_name": "Edelweiss Greater China Equity Off-shore Fund - Regular Plan - Growth Option",
                },
            ]
        return []

    monkeypatch.setattr(mfs.AmfiSchemeClient, "search_schemes", fake_search)

    code, display, source, confidence = await mfs.resolve_scheme_identifier(
        "Edelweiss Greater China Equity Offshore Fund Direct Growth",
    )
    assert code == "140243"
    assert source == "resolved_scheme"
    assert confidence >= 0.7


@pytest.mark.asyncio
async def test_resolve_pgim_global_equity_fof(monkeypatch):
    async def fake_search(query: str, *, limit: int = 12):
        if "FoF" in query and "Fund of Fund" not in query:
            return []
        if "PGIM India Global Equity" in query or "Fund of Fund" in query:
            return [
                {
                    "scheme_code": "138528",
                    "scheme_name": "PGIM India Global Equity Opportunities Fund of Fund- Direct Plan - Growth",
                },
                {
                    "scheme_code": "138523",
                    "scheme_name": "PGIM India Global Equity Opportunities Fund of Fund- Growth",
                },
            ]
        return []

    monkeypatch.setattr(mfs.AmfiSchemeClient, "search_schemes", fake_search)

    code, display, source, confidence = await mfs.resolve_scheme_identifier(
        "PGIM India Global Equity Opportunities FoF Direct Growth",
    )
    assert code == "138528"
    assert source == "resolved_scheme"
    assert confidence >= 0.7


@pytest.mark.asyncio
async def test_resolve_hdfc_short_term_debt_direct_growth(monkeypatch):
    async def fake_search(query: str, *, limit: int = 12):
        if "HDFC Short Term Debt" in query:
            return [
                {
                    "scheme_code": "133367",
                    "scheme_name": "HDFC Short Term  Debt Fund - Normal IDCW - Direct Plan",
                },
                {
                    "scheme_code": "119016",
                    "scheme_name": "HDFC Short Term  Debt Fund - Growth Option - Direct Plan",
                },
            ]
        return []

    monkeypatch.setattr(mfs.AmfiSchemeClient, "search_schemes", fake_search)

    code, display, source, confidence = await mfs.resolve_scheme_identifier(
        "HDFC Short Term Debt Fund Direct Plan Growth",
    )
    assert code == "119016"
    assert source == "resolved_scheme"
    assert confidence >= 0.7


@pytest.mark.asyncio
async def test_resolve_motilal_oswal_elss_name(monkeypatch):
    async def fake_search(query: str, *, limit: int = 12):
        if "direct" in query.lower() or "growth" in query.lower():
            return []
        if query == "Motilal Oswal ELSS Tax Saver":
            return [{
                "scheme_code": "133386",
                "scheme_name": "Motilal Oswal ELSS Tax Saver Fund - Direct Plan - Growth",
            }]
        return []

    monkeypatch.setattr(mfs.AmfiSchemeClient, "search_schemes", fake_search)

    code, display, source, confidence = await mfs.resolve_scheme_identifier(
        "Motilal Oswal ELSS Tax Saver Fund Direct Growth",
    )
    assert code == "133386"
    assert source == "resolved_scheme"
    assert confidence >= 0.7


@pytest.mark.asyncio
async def test_resolve_edelweiss_mutual_fund_name(monkeypatch):
    async def fake_search(query: str, *, limit: int = 12):
        if query == "Edelweiss Recently Listed IPO Fund":
            return [
                {
                    "scheme_code": "140228",
                    "scheme_name": "Edelweiss Recently Listed IPO Fund - Direct Plan - Growth",
                },
                {
                    "scheme_code": "140227",
                    "scheme_name": "Edelweiss Recently Listed IPO Fund - Regular Plan - Growth",
                },
            ]
        return []

    monkeypatch.setattr(mfs.AmfiSchemeClient, "search_schemes", fake_search)

    code, display, source, confidence = await mfs.resolve_scheme_identifier(
        "Edelweiss Recently Listed IPO Fund Direct Growth",
    )
    assert code == "140228"
    assert source == "resolved_scheme"
    assert confidence >= 0.7
    assert "Edelweiss" in display


@pytest.mark.asyncio
async def test_preview_reuses_cached_scheme_without_external_lookup(monkeypatch):
    from app.services.csv_import_studio_service import build_studio_rows

    name = "Edelweiss Recently Listed IPO Fund Direct Growth"
    mfs._SCHEME_CACHE[name.lower()] = (
        "140228",
        "Edelweiss Recently Listed IPO Fund - Direct Plan - Growth",
        0.92,
    )

    async def fail_external(*_args, **_kwargs):
        raise AssertionError("resolve_identifier_for_module should not run when resolve_external=False")

    monkeypatch.setattr(
        "app.services.security_resolution.resolve_identifier_for_module",
        fail_external,
    )

    rows = [{
        "Date": "2024-06-01",
        "Fund": name,
        "Qty": "10",
        "Price": "25.5",
    }]
    mapping = {
        "Date": "trade_date",
        "Fund": "security_name",
        "Qty": "quantity",
        "Price": "buy_price",
    }
    studio_rows = await build_studio_rows(
        rows,
        mapping,
        default_module_type="mutual_fund",
        default_currency="INR",
        resolve_external=False,
    )
    parsed = studio_rows[0].parsed
    assert parsed.identifier == "140228"
    assert parsed.currency == "INR"
    assert studio_rows[0].included is True
