from app.modules.yfinance_quote import YFinanceQuoteModule


class EtfModule(YFinanceQuoteModule):
    """Exchange-traded fund positions priced by ticker symbol."""

    ticker_label = "Ticker Symbol"
    quantity_label = "Shares"
    price_label = "Price Per Share"
    default_name = "ETF"

    @property
    def asset_type(self) -> str:
        return "etf"
