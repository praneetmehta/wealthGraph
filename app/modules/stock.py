from app.modules.yfinance_quote import YFinanceQuoteModule


class StockModule(YFinanceQuoteModule):
    """Publicly traded equity positions priced by ticker symbol."""

    ticker_label = "Ticker Symbol"
    quantity_label = "Shares"
    price_label = "Price Per Share"
    default_name = "Stock"

    @property
    def asset_type(self) -> str:
        return "stock"
