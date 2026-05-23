"""Map portfolio holdings to news search terms and relevance filters."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Tuple

from app.models.models import Asset
from app.schemas.analytics import AssetPnLItem
from app.schemas.news import NewsArticle

TICKER_MODULE_TYPES = frozenset({"stock", "etf", "mutual_fund", "commodities", "bonds"})

# Tickers that double as common English words — never search or match on the bare symbol alone.
COMMON_WORD_TICKERS = frozenset({
    "ADD", "AGO", "ALL", "ANY", "ARE", "BIG", "BOOM", "BUD", "CAN", "CAT", "COST",
    "EDIT", "ELSE", "FAST", "FUN", "GAIN", "GO", "GOOD", "HAS", "HELP", "HIGH",
    "HOPE", "IT", "KEY", "LIFE", "LOVE", "LOW", "MAIN", "MEET", "MOVE", "NEXT",
    "NICE", "NOW", "ON", "OPEN", "OUT", "PLAY", "POST", "READ", "REAL", "RIDE",
    "RUN", "SAFE", "SAVE", "SEE", "SHIP", "SITE", "SO", "SOLO", "SPY", "STAR",
    "SUN", "TAP", "TEAM", "TREE", "TRUE", "TURN", "TYPE", "UNIT", "US", "WANT",
    "WELL", "WIN", "WORK", "YOU",
})

# Backward-compatible alias used in query quoting.
AMBIGUOUS_TICKERS = COMMON_WORD_TICKERS

# Preferred Google News phrases for well-known tickers (avoids homograph noise like SPY/spy).
TICKER_QUERY_ALIASES: dict[str, Tuple[str, ...]] = {
    "SPY": ("SPY ETF", "S&P 500 ETF", "SPDR S&P 500"),
    "QQQ": ("QQQ ETF", "Nasdaq 100 ETF", "Invesco QQQ"),
    "IWM": ("IWM ETF", "Russell 2000 ETF"),
    "DIA": ("DIA ETF", "Dow Jones ETF"),
    "VTI": ("VTI ETF", "total stock market ETF"),
    "VOO": ("VOO ETF", "Vanguard S&P 500"),
    "IVV": ("IVV ETF", "S&P 500 ETF"),
    "GLD": ("GLD ETF", "gold ETF", "gold price"),
    "IAU": ("IAU ETF", "gold price"),
    "SLV": ("SLV ETF", "silver price"),
    "USO": ("USO ETF", "oil price", "crude oil"),
    "UNG": ("UNG ETF", "natural gas price"),
}

COMMODITY_TOPIC_ALIASES: dict[str, Tuple[str, ...]] = {
    "GLD": ("gold", "gold price"),
    "IAU": ("gold", "gold price"),
    "SGOL": ("gold", "gold price"),
    "SLV": ("silver", "silver price"),
    "SIVR": ("silver", "silver price"),
    "USO": ("oil", "crude oil", "WTI"),
    "UCO": ("oil", "crude oil"),
    "BNO": ("brent crude", "oil"),
    "UNG": ("natural gas",),
    "PPLT": ("platinum",),
    "PALL": ("palladium",),
    "CPER": ("copper", "copper price"),
    "DBA": ("agriculture", "grain"),
    "WEAT": ("wheat",),
    "CORN": ("corn futures", "corn ETF"),
    "GC=F": ("gold futures", "gold price"),
    "SI=F": ("silver futures", "silver price"),
    "CL=F": ("crude oil", "WTI"),
    "NG=F": ("natural gas",),
}

CRYPTO_SYMBOL_ALIASES: dict[str, Tuple[str, ...]] = {
    "bitcoin": ("BTC", "bitcoin"),
    "ethereum": ("ETH", "ethereum"),
    "solana": ("SOL", "solana"),
    "ripple": ("XRP", "ripple"),
    "cardano": ("ADA", "cardano"),
    "dogecoin": ("DOGE", "dogecoin"),
    "polkadot": ("DOT", "polkadot"),
    "litecoin": ("LTC", "litecoin"),
}

FINANCIAL_CONTEXT = re.compile(
    r"(?:"
    r"\b(stock|stocks|share|shares|etf|etfs|fund|funds|market|markets|trading|trader|"
    r"investor|investors|invest|investment|nasdaq|nyse|s&p|portfolio|dividend|equity|"
    r"equities|ticker|index|futures|bond|yield|earnings|revenue|wall street|analyst|"
    r"upgrade|downgrade|price|prices|rally|surge|drop|fell|rose|gained|lost|closes|"
    r"closed|record|percent|point|points|bull|bear|ipo|buy|sell|hold|outlook)\b"
    r"|\$"
    r"|\%"
    r"|new (?:high|low|record)"
    r")",
    re.I,
)


def _is_homograph_ticker(ticker: str) -> bool:
    """True when a ticker symbol is likely to collide with normal English words."""
    upper = ticker.strip().upper()
    if not upper:
        return False
    if upper in COMMON_WORD_TICKERS:
        return True
    # Very short alpha symbols (ON, IT, …) almost always collide in news search.
    return len(upper) <= 2 and upper.isalpha()


@dataclass(frozen=True)
class HoldingNewsProfile:
    """One portfolio position mapped to news search terms."""

    asset_id: int
    label: str
    module_type: str
    current_value: float
    ticker: Optional[str]
    match_terms: Tuple[str, ...]
    query_phrases: Tuple[str, ...]

    @property
    def search_terms(self) -> Tuple[str, ...]:
        """Backward-compatible flattened term list."""
        extra = ()
        if self.ticker and not _is_homograph_ticker(self.ticker):
            extra = (self.ticker,)
        return _dedupe_terms((*self.match_terms, *extra))


def _dedupe_terms(terms: Iterable[str]) -> Tuple[str, ...]:
    seen: set[str] = set()
    ordered: List[str] = []
    for raw in terms:
        term = raw.strip()
        if not term:
            continue
        key = term.lower()
        if key in seen:
            continue
        seen.add(key)
        ordered.append(term)
    return tuple(ordered)


def _query_phrases_for_ticker(
    ticker: str,
    module_type: str,
    friendly_name: str,
) -> Tuple[str, ...]:
    upper = ticker.upper()
    if upper in TICKER_QUERY_ALIASES:
        return TICKER_QUERY_ALIASES[upper]

    phrases: List[str] = []
    name = friendly_name.strip()
    if name and name.upper() != upper and len(name) >= 3:
        if module_type == "stock":
            phrases.append(f"{name} stock")
        elif module_type == "etf":
            phrases.append(f"{name} ETF")
        else:
            phrases.append(name)

    if module_type == "etf":
        phrases.append(f"{upper} ETF")
    elif module_type in TICKER_MODULE_TYPES:
        phrases.append(f"{upper} stock")

    if not _is_homograph_ticker(upper):
        phrases.append(upper)

    return _dedupe_terms(phrases)


def _match_terms_for_ticker(
    ticker: str,
    module_type: str,
    friendly_name: str,
) -> Tuple[str, ...]:
    upper = ticker.upper()
    terms: List[str] = list(TICKER_QUERY_ALIASES.get(upper, ()))
    terms.extend(COMMODITY_TOPIC_ALIASES.get(upper, ()))

    name = friendly_name.strip()
    if name and name.upper() != upper and len(name) >= 3:
        terms.append(name)

    if module_type == "etf" and f"{upper} ETF" not in terms:
        terms.append(f"{upper} ETF")

    if not _is_homograph_ticker(upper):
        terms.append(upper)

    return _dedupe_terms(terms)


def build_holding_news_profile(
    asset: Asset,
    *,
    current_value: float,
) -> Optional[HoldingNewsProfile]:
    """Build a profile with distinct query vs match terms for one asset."""
    metadata = asset.asset_metadata or {}
    ticker: Optional[str] = None
    match_terms: Tuple[str, ...] = ()
    query_phrases: Tuple[str, ...] = ()

    if asset.module_type in TICKER_MODULE_TYPES:
        ticker = str(metadata.get("ticker", "")).strip().upper() or None
        if not ticker:
            return None
        query_phrases = _query_phrases_for_ticker(ticker, asset.module_type, asset.friendly_name)
        match_terms = _match_terms_for_ticker(ticker, asset.module_type, asset.friendly_name)
        label = ticker
    elif asset.module_type == "crypto":
        coin_id = str(metadata.get("coin_id", "")).strip().lower()
        if not coin_id:
            return None
        label = coin_id.replace("-", " ").title()
        match_terms = _dedupe_terms([
            coin_id.replace("-", " "),
            *CRYPTO_SYMBOL_ALIASES.get(coin_id, ()),
            coin_id,
        ])
        query_phrases = match_terms
    elif asset.module_type == "real_estate":
        name = str(metadata.get("name", "")).strip() or asset.friendly_name.strip()
        prop_type = str(metadata.get("property_type", "")).strip()
        if not name and not prop_type:
            return None
        label = name or prop_type.title()
        terms: List[str] = []
        if name:
            terms.append(name)
        if prop_type:
            terms.extend([f"{prop_type} housing", f"{prop_type} real estate"])
        match_terms = _dedupe_terms(terms)
        query_phrases = match_terms
    elif asset.module_type in ("manual", "private", "cash", "retirement"):
        name = str(metadata.get("name", "")).strip() or asset.friendly_name.strip()
        if not name:
            return None
        label = name
        match_terms = (name,)
        query_phrases = (name,)
    else:
        return None

    if not query_phrases:
        return None

    return HoldingNewsProfile(
        asset_id=asset.id or 0,
        label=label,
        module_type=asset.module_type,
        current_value=current_value,
        ticker=ticker,
        match_terms=match_terms,
        query_phrases=query_phrases,
    )


def build_holding_profiles(
    assets: Sequence[Asset],
    pnl_by_asset_id: dict[int, AssetPnLItem],
    *,
    module_types: Sequence[str],
    limit: int = 6,
) -> List[HoldingNewsProfile]:
    """Return holdings in a category sorted by portfolio value."""
    allowed = set(module_types)
    profiles: List[HoldingNewsProfile] = []

    for asset in assets:
        if asset.id is None or asset.module_type not in allowed:
            continue
        pnl = pnl_by_asset_id.get(asset.id)
        value = float(pnl.current_value) if pnl else 0.0
        if value <= 0:
            continue
        profile = build_holding_news_profile(asset, current_value=value)
        if profile is not None:
            profiles.append(profile)

    profiles.sort(key=lambda row: row.current_value, reverse=True)
    return profiles[:limit]


def holdings_fingerprint(profiles: Sequence[HoldingNewsProfile]) -> str:
    """Stable cache key fragment from queried holdings."""
    if not profiles:
        return "none"
    return "|".join(f"{row.asset_id}:{row.label}" for row in profiles)


def all_search_terms(profiles: Sequence[HoldingNewsProfile]) -> Tuple[str, ...]:
    """Flatten match terms across profiles."""
    merged: List[str] = []
    for profile in profiles:
        merged.extend(profile.match_terms)
    return _dedupe_terms(merged)


def build_google_query(terms: Sequence[str], *, max_terms: int = 6) -> str:
    """Build a Google News RSS search query from explicit phrases."""
    parts: List[str] = []
    for term in terms[:max_terms]:
        cleaned = term.strip()
        if not cleaned:
            continue
        if " " in cleaned or _is_homograph_ticker(cleaned):
            parts.append(f'"{cleaned}"')
        else:
            parts.append(cleaned)
    return " OR ".join(parts)


def build_holding_google_query(profile: HoldingNewsProfile) -> str:
    """Contextual Google News query for a single holding."""
    return build_google_query(profile.query_phrases, max_terms=4)


def build_holding_queries(profiles: Sequence[HoldingNewsProfile]) -> List[str]:
    """One focused Google News query per top holding."""
    return [build_holding_google_query(profile) for profile in profiles[:4]]


def build_category_scoped_query(
    holding_query: str,
    *,
    scope_terms: Sequence[str],
    recency: str = "7d",
) -> str:
    """Wrap a holding query with category scope so homograph tickers stay in-domain."""
    scoped = holding_query.strip()
    if not scoped:
        return scoped

    if scope_terms:
        scope = " OR ".join(term.strip() for term in scope_terms if term.strip())
        if scope:
            scoped = f"({scoped}) ({scope})"

    if recency:
        scoped = f"{scoped} when:{recency}"

    return scoped


def re_boundary_match(haystack: str, needle: str) -> bool:
    """Word-boundary match for short tokens."""
    return bool(re.search(rf"\b{re.escape(needle)}\b", haystack, re.I))


def _phrase_in_text(haystack: str, phrase: str) -> bool:
    lowered = haystack.lower()
    needle = phrase.lower()
    if " " in needle:
        return needle in lowered
    return re_boundary_match(lowered, needle)


def _ticker_match(haystack: str, ticker: str, module_type: str) -> bool:
    upper = ticker.upper()
    if _is_homograph_ticker(upper):
        if not re_boundary_match(haystack, upper):
            return False
        return FINANCIAL_CONTEXT.search(haystack) is not None

    if re_boundary_match(haystack, upper):
        return True

    if module_type == "etf" and _phrase_in_text(haystack, f"{upper} ETF"):
        return True

    return False


def article_matches_profile(article: NewsArticle, profile: HoldingNewsProfile) -> bool:
    """True when an article is plausibly about this specific holding."""
    haystack = f"{article.title} {article.summary or ''}"

    for term in profile.match_terms:
        if _phrase_in_text(haystack, term):
            if profile.ticker and term.upper() == profile.ticker and _is_homograph_ticker(profile.ticker):
                if not FINANCIAL_CONTEXT.search(haystack):
                    continue
            return True

    if profile.ticker and _ticker_match(haystack, profile.ticker, profile.module_type):
        return True

    return False


def article_matches_profiles(
    article: NewsArticle,
    profiles: Sequence[HoldingNewsProfile],
) -> bool:
    """True when an article matches at least one holding profile."""
    if not profiles:
        return True
    return any(article_matches_profile(article, profile) for profile in profiles)


def article_matches_terms(article: NewsArticle, terms: Sequence[str]) -> bool:
    """Legacy flat-term matcher — prefer article_matches_profiles when possible."""
    if not terms:
        return True
    haystack = f"{article.title} {article.summary or ''}"
    for term in terms:
        needle = term.strip()
        if not needle:
            continue
        if _is_homograph_ticker(needle):
            if re_boundary_match(haystack, needle) and FINANCIAL_CONTEXT.search(haystack):
                return True
            continue
        if _phrase_in_text(haystack, needle):
            return True
    return False


def extract_search_terms(asset: Asset) -> Tuple[str, ...]:
    """Build flattened search terms from a single asset record."""
    profile = build_holding_news_profile(asset, current_value=1.0)
    if profile is None:
        return ()
    return profile.search_terms
