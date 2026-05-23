"""Resolve mutual fund names to AMFI scheme codes (India) with US ticker fallback."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Set, Tuple

ProgressFn = Callable[[dict], None]

from app.services.amfi_scheme_client import AmfiSchemeClient
from app.services.csv_import_field_mappers import (
    is_likely_company_name,
    is_likely_date_or_timestamp,
    is_likely_isin,
    is_likely_transaction_code,
)
from app.services.ticker_resolution import (
    _looks_like_ticker,
    resolve_security_identifier as resolve_yahoo_ticker,
)

_SCHEME_CACHE: Dict[str, Tuple[str, str, float]] = {}
SCHEME_CODE_RE = re.compile(r"^\d{4,8}$")
MIN_MATCH_CONFIDENCE = 0.58

# Plan / distribution terms — stripped from AMFI search, used only when scoring.
_PLAN_TERM_REMOVALS = (
    r"\bdirect plan growth option\b",
    r"\bregular plan growth option\b",
    r"\bdirect plan growth\b",
    r"\bregular plan growth\b",
    r"\bdirect growth\b",
    r"\bregular growth\b",
    r"\bgrowth option\b",
    r"\bdirect plan\b",
    r"\bregular plan\b",
    r"\bdirect\b",
    r"\bregular\b",
    r"\bgrowth\b",
    r"\bidcw\b",
    r"\bdividend\b",
    r"\bbonus\b",
    r"\bplan\b",
    r"\boption\b",
)

_TOKEN_STOPWORDS = frozenset({
    "fund", "funds", "plan", "option", "the", "a", "an", "of", "and", "india",
    "direct", "regular", "growth", "idcw", "dividend", "bonus",
})


@dataclass(frozen=True)
class PlanPreferences:
    """Broker label hints used to pick the right AMFI scheme variant."""

    plan: Optional[str] = None  # direct | regular
    distribution: Optional[str] = None  # growth | idcw | dividend | bonus
    wants_fof: bool = False


def _normalize_fund_text(text: str) -> str:
    """Normalize broker CSV naming to AMFI-style tokens."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    t = re.sub(r"\bfof\b", "Fund of Fund", t, flags=re.I)
    t = re.sub(r"\bfund of funds\b", "Fund of Fund", t, flags=re.I)
    t = re.sub(r"\boff\s*shore\b", "Off-shore", t, flags=re.I)
    t = re.sub(r"\boffshore\b", "Off-shore", t, flags=re.I)
    return t.strip()


def _strip_plan_terms(text: str) -> str:
    """Remove plan/distribution words — search on core fund identity only."""
    t = _normalize_fund_text(text)
    for pattern in _PLAN_TERM_REMOVALS:
        t = re.sub(pattern, " ", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip(" -")


def _extract_plan_preferences(query: str) -> PlanPreferences:
    """Parse direct/regular and growth/idcw hints from the broker label."""
    q = query.lower()
    plan: Optional[str] = None
    if "direct" in q and "regular" not in q:
        plan = "direct"
    elif "regular" in q:
        plan = "regular"

    distribution: Optional[str] = None
    if "growth" in q:
        distribution = "growth"
    elif "idcw" in q:
        distribution = "idcw"
    elif "dividend" in q:
        distribution = "dividend"
    elif "bonus" in q:
        distribution = "bonus"

    wants_fof = bool(re.search(r"\bfof\b", q)) or "fund of fund" in q
    return PlanPreferences(plan=plan, distribution=distribution, wants_fof=wants_fof)


def _canonical_compare_text(text: str) -> str:
    t = _strip_plan_terms(text).lower()
    t = re.sub(r"[^\w\s-]", " ", t)
    t = re.sub(r"\s+", " ", t)
    t = t.replace("off-shore", "offshore")
    return t.strip()


def _tokens(text: str) -> Set[str]:
    return {
        word
        for word in _canonical_compare_text(text).split()
        if word not in _TOKEN_STOPWORDS and len(word) > 1
    }


def _plan_qualified_search_queries(core: str, prefs: PlanPreferences) -> List[str]:
    """Build AMFI search strings that include plan/distribution hints for disambiguation."""
    if not core:
        return []

    queries: List[str] = []
    plan = prefs.plan
    distribution = prefs.distribution

    if plan == "direct" and distribution == "growth":
        queries.extend([
            f"{core} Direct Growth",
            f"{core} Growth Direct",
            f"{core} Direct Plan Growth",
        ])
    elif plan == "direct" and distribution in ("idcw", "dividend"):
        label = "IDCW" if distribution == "idcw" else "Dividend"
        queries.extend([
            f"{core} Direct {label}",
            f"{core} Direct Plan {label}",
        ])
    elif plan == "regular" and distribution == "growth":
        queries.extend([
            f"{core} Regular Growth",
            f"{core} Regular Plan Growth",
        ])
    elif plan == "direct":
        queries.extend([f"{core} Direct", f"{core} Direct Plan"])
    elif plan == "regular":
        queries.extend([f"{core} Regular", f"{core} Regular Plan"])
    elif distribution == "growth":
        queries.append(f"{core} Growth")

    deduped: List[str] = []
    seen: set[str] = set()
    for candidate in queries:
        cleaned = re.sub(r"\s+", " ", candidate.strip(" -"))
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            deduped.append(cleaned)
    return deduped


def _scheme_query_variants(query: str) -> List[str]:
    """
    AMFI search queries: plan-qualified strings first, then core fund identity fallbacks.

    Core variants strip direct/growth so broad name matches still work; when the broker
    label includes plan hints, plan-qualified queries are tried first so sibling schemes
    (e.g. regular growth vs direct growth) do not tie at the same score.
    """
    raw = (query or "").strip()
    if not raw:
        return []

    prefs = _extract_plan_preferences(raw)
    seeds: List[str] = []
    core = _strip_plan_terms(raw)
    if core:
        seeds.append(core)

    if re.search(r"\bfof\b", raw, re.I):
        expanded = re.sub(r"\bfof\b", "Fund of Fund", raw, flags=re.I)
        stripped = _strip_plan_terms(expanded)
        if stripped and stripped.lower() not in {s.lower() for s in seeds}:
            seeds.append(stripped)

    variants: List[str] = []
    seen: set[str] = set()

    def add(candidate: str) -> None:
        cleaned = re.sub(r"\s+", " ", candidate.strip(" -"))
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            variants.append(cleaned)

    for plan_query in _plan_qualified_search_queries(core, prefs):
        add(plan_query)

    for seed in seeds:
        add(seed)
        if seed.lower().endswith(" fund"):
            add(seed[: -len(" fund")].strip())

        words = seed.split()
        for count in (7, 6, 5, 4, 3):
            if len(words) >= count:
                add(" ".join(words[:count]))

    return variants


def _looks_like_scheme_code(value: str) -> bool:
    return bool(SCHEME_CODE_RE.match((value or "").strip()))


def _scheme_name_has_plan_term(name_lower: str, term: str) -> bool:
    if term == "direct":
        return "direct" in name_lower
    if term == "regular":
        return "regular" in name_lower
    if term == "growth":
        return "growth" in name_lower
    if term in ("idcw", "dividend"):
        return term in name_lower or "dividend" in name_lower
    if term == "bonus":
        return "bonus" in name_lower
    return False


def _plan_requirements_met(prefs: PlanPreferences, scheme_name: str) -> bool:
    """Reject AMFI schemes that contradict explicit broker plan/distribution hints."""
    name_lower = scheme_name.lower()

    if prefs.plan == "direct":
        if "regular" in name_lower and "direct" not in name_lower:
            return False
        if not _scheme_name_has_plan_term(name_lower, "direct"):
            return False
    elif prefs.plan == "regular":
        if "direct" in name_lower and "regular" not in name_lower:
            return False
        if not _scheme_name_has_plan_term(name_lower, "regular"):
            return False

    if prefs.distribution == "growth":
        if "idcw" in name_lower or "dividend" in name_lower:
            return False
        if not _scheme_name_has_plan_term(name_lower, "growth"):
            return False
    elif prefs.distribution in ("idcw", "dividend"):
        if "growth" in name_lower and not (
            "idcw" in name_lower or "dividend" in name_lower
        ):
            return False
        if not _scheme_name_has_plan_term(name_lower, prefs.distribution):
            return False
    elif prefs.distribution == "bonus":
        if not _scheme_name_has_plan_term(name_lower, "bonus"):
            return False

    return True


def _apply_plan_preference_score(
    confidence: float,
    prefs: PlanPreferences,
    scheme_name: str,
) -> float:
    """Boost/penalize candidates using direct/regular and growth/idcw hints."""
    name_lower = scheme_name.lower()

    if prefs.plan == "direct":
        if "direct" in name_lower and "regular" not in name_lower:
            confidence += 0.12
        elif "regular" in name_lower:
            confidence -= 0.35
        else:
            confidence -= 0.35
    elif prefs.plan == "regular":
        if "regular" in name_lower:
            confidence += 0.12
        elif "direct" in name_lower:
            confidence -= 0.25
        else:
            confidence -= 0.20

    if prefs.distribution == "growth":
        if "growth" in name_lower:
            confidence += 0.10
        elif "idcw" in name_lower or "dividend" in name_lower:
            confidence -= 0.30
        else:
            confidence -= 0.25
    elif prefs.distribution in ("idcw", "dividend"):
        if prefs.distribution in name_lower or "dividend" in name_lower:
            confidence += 0.10
        elif "growth" in name_lower:
            confidence -= 0.25
        else:
            confidence -= 0.20
    elif prefs.distribution == "bonus":
        if "bonus" in name_lower:
            confidence += 0.10
        else:
            confidence -= 0.20

    if prefs.wants_fof and "fund of fund" in name_lower:
        confidence += 0.05
    if prefs.wants_fof and "etf" in name_lower:
        confidence -= 0.15

    return confidence


def _candidate_rank_key(
    query: str,
    scheme_name: str,
    confidence: float,
    *,
    from_plan_qualified_search: bool,
    search_rank: int,
) -> Tuple[float, int, int, int, int, int, float]:
    """Sort key: higher is better; search_rank lower is better within ties."""
    prefs = _extract_plan_preferences(query)
    name_lower = scheme_name.lower()

    plan_hits = 0
    if prefs.plan and _scheme_name_has_plan_term(name_lower, prefs.plan):
        plan_hits += 1
    if prefs.distribution and _scheme_name_has_plan_term(name_lower, prefs.distribution):
        plan_hits += 1

    phrase_hit = 0
    if prefs.plan == "direct" and prefs.distribution == "growth":
        if (
            "direct growth" in name_lower
            or "growth direct" in name_lower
            or "direct plan growth" in name_lower
            or "growth option direct" in name_lower
        ):
            phrase_hit = 1

    q_core = _canonical_compare_text(_strip_plan_terms(query))
    n_core = _canonical_compare_text(_strip_plan_terms(scheme_name))
    core_exact = 1 if q_core == n_core else 0
    q_tokens = _tokens(_strip_plan_terms(query))
    n_tokens = _tokens(scheme_name)
    overlap = len(q_tokens & n_tokens) / len(q_tokens | n_tokens) if q_tokens and n_tokens else 0.0

    return (
        confidence,
        1 if from_plan_qualified_search else 0,
        -search_rank if from_plan_qualified_search else 0,
        plan_hits,
        phrase_hit,
        core_exact,
        overlap,
    )


def _score_scheme(query: str, scheme_name: str) -> float:
    """Score how well an AMFI scheme name matches the broker fund label."""
    prefs = _extract_plan_preferences(query)
    q_core = _strip_plan_terms(query)
    q_norm = _canonical_compare_text(q_core)
    n_norm = _canonical_compare_text(scheme_name)
    q_tokens = _tokens(q_core)
    n_tokens = _tokens(scheme_name)
    if not q_tokens or not n_tokens:
        return 0.0

    overlap = len(q_tokens & n_tokens) / len(q_tokens | n_tokens)
    confidence = 0.5 + overlap * 0.45

    if q_norm == n_norm:
        confidence = 0.96
    elif q_norm in n_norm or n_norm in q_norm:
        confidence = max(confidence, 0.88)

    confidence = _apply_plan_preference_score(confidence, prefs, scheme_name)
    return min(max(confidence, 0.0), 1.0)


def _variant_is_plan_qualified(variant: str, prefs: PlanPreferences) -> bool:
    variant_lower = variant.lower()
    if prefs.plan == "direct" and "direct" not in variant_lower:
        return False
    if prefs.plan == "regular" and "regular" not in variant_lower:
        return False
    if prefs.distribution == "growth" and "growth" not in variant_lower:
        return False
    if prefs.distribution in ("idcw", "dividend"):
        if prefs.distribution not in variant_lower and "dividend" not in variant_lower:
            return False
    return bool(prefs.plan or prefs.distribution)


async def _search_amfi_scheme(query: str) -> Optional[Tuple[str, str, float]]:
    query = (query or "").strip()
    if not query:
        return None

    cached = _SCHEME_CACHE.get(query.lower())
    if cached:
        return cached

    prefs = _extract_plan_preferences(query)
    best: Optional[Tuple[str, str, float]] = None
    best_rank: Optional[Tuple[float, int, int, int, int, int, float]] = None
    searched_variants: set[str] = set()

    for variant in _scheme_query_variants(query):
        vkey = variant.lower()
        if vkey in searched_variants:
            continue
        searched_variants.add(vkey)
        from_plan_search = _variant_is_plan_qualified(variant, prefs)

        variant_cached = _SCHEME_CACHE.get(vkey)
        if variant_cached:
            code, name, confidence = variant_cached
            if _plan_requirements_met(prefs, name):
                rank = _candidate_rank_key(
                    query,
                    name,
                    confidence,
                    from_plan_qualified_search=from_plan_search,
                    search_rank=0,
                )
                if best is None or rank > best_rank:
                    best = variant_cached
                    best_rank = rank
            continue

        results = await AmfiSchemeClient.search_schemes(variant)
        if not results:
            continue

        variant_best: Optional[Tuple[str, str, float]] = None
        variant_best_rank: Optional[Tuple[float, int, int, int, int, int, float]] = None
        for search_rank, item in enumerate(results):
            code = str(item.get("scheme_code") or "").strip()
            name = str(item.get("scheme_name") or "").strip()
            if not code or not name:
                continue
            if not _plan_requirements_met(prefs, name):
                continue
            confidence = _score_scheme(query, name)
            if confidence < MIN_MATCH_CONFIDENCE:
                continue
            candidate = (code, name, confidence)
            rank = _candidate_rank_key(
                query,
                name,
                confidence,
                from_plan_qualified_search=from_plan_search,
                search_rank=search_rank,
            )
            if variant_best is None or rank > variant_best_rank:
                variant_best = candidate
                variant_best_rank = rank
            if best is None or rank > best_rank:
                best = candidate
                best_rank = rank

        if variant_best:
            _SCHEME_CACHE[vkey] = variant_best

    if best and best[2] >= MIN_MATCH_CONFIDENCE:
        _SCHEME_CACHE[query.lower()] = best
        return best
    return None


def resolve_scheme_from_cache(value: str) -> Optional[Tuple[str, str, str, float]]:
    raw = (value or "").strip()
    if not raw:
        return None
    cached = _SCHEME_CACHE.get(raw.lower())
    if not cached:
        return None
    code, name, confidence = cached
    return code, name, "resolved_scheme", confidence


def resolve_scheme_local(value: str) -> Tuple[str, str, str, float]:
    raw = (value or "").strip()
    if not raw:
        return "", "", "raw", 0.0
    if _looks_like_scheme_code(raw):
        return raw, raw, "scheme_code", 0.98
    if _looks_like_ticker(raw):
        return raw.upper(), raw.upper(), "ticker", 0.95
    if len(raw) >= 3:
        return "", raw, "unresolved_scheme", 0.0
    return raw.upper(), raw, "raw", 0.45


async def resolve_scheme_identifier(value: str) -> Tuple[str, str, str, float]:
    """
    Resolve a mutual fund name or code.

    Returns (identifier, display_name, source, confidence).
    identifier is AMFI scheme_code for Indian funds, or Yahoo ticker for US funds.
    """
    raw = (value or "").strip()
    if not raw:
        return "", "", "raw", 0.0

    local = resolve_scheme_local(raw)
    if local[2] == "scheme_code":
        meta = await AmfiSchemeClient.get_scheme_meta(raw)
        name = meta.get("scheme_name") if meta else raw
        return raw, name or raw, "resolved_scheme", 0.99
    if local[2] == "ticker":
        return local

    found = await _search_amfi_scheme(raw)
    if found:
        code, name, confidence = found
        return code, name, "resolved_scheme", confidence

    if _looks_like_ticker(raw):
        yahoo = await resolve_yahoo_ticker(raw)
        if yahoo[0]:
            return yahoo

    return "", raw, "unresolved_scheme", 0.0


def needs_scheme_resolution(value: str) -> bool:
    raw = (value or "").strip()
    if not raw:
        return False
    if _looks_like_scheme_code(raw) or _looks_like_ticker(raw):
        return False
    if is_likely_date_or_timestamp(raw) or is_likely_transaction_code(raw):
        return False
    return is_likely_isin(raw) or is_likely_company_name(raw)


async def prefetch_scheme_identifiers(
    values: List[str],
    *,
    on_progress: Optional[ProgressFn] = None,
) -> None:
    seen: set[str] = set()
    pending: List[str] = []
    for value in values:
        key = (value or "").strip()
        if not key or key.lower() in seen:
            continue
        seen.add(key.lower())
        if not needs_scheme_resolution(key):
            continue
        pending.append(key)

    total = len(pending)
    for index, key in enumerate(pending, start=1):
        label = key if len(key) <= 36 else f"{key[:33]}…"
        if on_progress:
            on_progress({
                "type": "progress",
                "phase": "resolving",
                "progress": 20 + int(58 * (index - 1) / max(total, 1)),
                "message": f"Looking up fund {label}… ({index}/{total})",
                "current": index,
                "total": total,
                "lookup_label": label,
            })
        identifier, display, _source, _confidence = await resolve_scheme_identifier(key)
        if on_progress:
            if identifier:
                message = f"Resolved {display or label} → {identifier}"
            else:
                message = f"No scheme match for {label} ({index}/{total})"
            on_progress({
                "type": "progress",
                "phase": "resolving",
                "progress": 20 + int(58 * index / max(total, 1)),
                "message": message,
                "current": index,
                "total": total,
                "lookup_label": label,
                "resolved_label": display or label,
                "resolved_ticker": identifier or None,
            })
