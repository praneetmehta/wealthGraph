"""Map CoinGecko-style coin ids and common aliases to exchange symbols."""

from __future__ import annotations

from typing import Dict, Optional

# CoinGecko id -> trading symbol (Binance / CryptoCompare fsym).
COIN_ID_TO_SYMBOL: Dict[str, str] = {
    "bitcoin": "BTC",
    "ethereum": "ETH",
    "tether": "USDT",
    "binancecoin": "BNB",
    "solana": "SOL",
    "ripple": "XRP",
    "usd-coin": "USDC",
    "cardano": "ADA",
    "dogecoin": "DOGE",
    "tron": "TRX",
    "polkadot": "DOT",
    "chainlink": "LINK",
    "litecoin": "LTC",
    "bitcoin-cash": "BCH",
    "avalanche-2": "AVAX",
    "shiba-inu": "SHIB",
    "uniswap": "UNI",
    "stellar": "XLM",
    "cosmos": "ATOM",
    "monero": "XMR",
    "ethereum-classic": "ETC",
    "filecoin": "FIL",
    "near": "NEAR",
    "aptos": "APT",
    "arbitrum": "ARB",
    "optimism": "OP",
    "polygon-ecosystem-token": "POL",
    "matic-network": "MATIC",
}


def coin_id_to_symbol(coin_id: str) -> Optional[str]:
    """Resolve a stored coin id to an exchange symbol when possible."""
    normalized = (coin_id or "").strip().lower()
    if not normalized:
        return None

    mapped = COIN_ID_TO_SYMBOL.get(normalized)
    if mapped:
        return mapped

    # Users may enter a bare symbol such as BTC or eth.
    compact = normalized.replace("-", "")
    if 2 <= len(compact) <= 10 and compact.isalnum():
        return compact.upper()

    return None
