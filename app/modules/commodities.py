from app.modules.yfinance_quote import YFinanceQuoteModule


class CommoditiesModule(YFinanceQuoteModule):
    """Commodity exposure via ETFs, ETNs, or futures symbols (e.g. GLD, SLV, GC=F)."""

    ticker_label = "Symbol (e.g. GLD, SLV, GC=F)"
    quantity_label = "Units"
    price_label = "Price Per Unit"
    default_name = "Commodity"

    @property
    def asset_type(self) -> str:
        return "commodities"
