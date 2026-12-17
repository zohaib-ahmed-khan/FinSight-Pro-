import json
import os
import re
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
import pandas as pd
import psxdata
import yfinance as yf
from dotenv import load_dotenv
from agno.agent import Agent
from agno.models.groq import Groq
from agno.team import Team
from agno.team.mode import TeamMode
from agno.tools.yfinance import YFinanceTools

load_dotenv()

DEFAULT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE

# All 50 Pakistan Stock Exchange (PSX) Companies Synced with playground.py
PSX_COMPANY_NAMES = {
    "SYS": "Systems Limited",
    "TRG": "TRG Pakistan Limited",
    "NETSOL": "NetSol Technologies Limited",
    "AVN": "Avanceon Limited",
    "LUCK": "Lucky Cement Limited",
    "DGKC": "D.G. Khan Cement Company",
    "MLCF": "Maple Leaf Cement Factory",
    "FCCL": "Fauji Cement Company Limited",
    "PIOC": "Pioneer Cement Limited",
    "CHCC": "Cherat Cement Company Limited",
    "KOHC": "Kohat Cement Company Limited",
    "MEBL": "Meezan Bank Limited",
    "HBL": "Habib Bank Limited",
    "UBL": "United Bank Limited",
    "MCB": "MCB Bank Limited",
    "BAFL": "Bank Alfalah Limited",
    "NBP": "National Bank of Pakistan",
    "ABL": "Allied Bank Limited",
    "FABL": "Faysal Bank Limited",
    "AKBL": "Askari Bank Limited",
    "OGDC": "Oil and Gas Development Company",
    "PPL": "Pakistan Petroleum Limited",
    "POL": "Pakistan Oilfields Limited",
    "MARI": "Mari Energies Limited",
    "PSO": "Pakistan State Oil",
    "HUBC": "The Hub Power Company",
    "KAPCO": "Kot Addu Power Company",
    "FFC": "Fauji Fertilizer Company",
    "EFERT": "Engro Fertilizers Limited",
    "ENGRO": "Engro Corporation Limited",
    "EPCL": "Engro Polymer and Chemicals",
    "LOTCHEM": "Lotte Chemical Pakistan",
    "LCI": "Lucky Core Industries Limited",
    "ILP": "Interloop Limited",
    "NML": "Nishat Mills Limited",
    "GATM": "Gul Ahmed Textile Mills",
    "MUGHAL": "Mughal Iron and Steel Industries",
    "ISL": "International Steels Limited",
    "PAEL": "Pak Elektron Limited",
    "SEARL": "The Searle Company Limited",
    "GLAXO": "GlaxoSmithKline Pakistan",
    "HINOON": "Highnoon Laboratories Limited",
    "INDU": "Indus Motor Company",
    "HCAR": "Honda Atlas Cars Pakistan",
    "MTL": "Millat Tractors Limited",
    "PTC": "Pakistan Telecommunication Company",
    "NESTLE": "Nestle Pakistan Limited",
    "COLG": "Colgate-Palmolive Pakistan",
    "NATF": "National Foods Limited",
    "UNITY": "Unity Foods Limited",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "application/json, text/html, */*",
}


def _http_get(url: str, timeout: int = 12, extra_headers: dict | None = None) -> bytes:
    req_headers = dict(HEADERS)
    if extra_headers:
        req_headers.update(extra_headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX) as resp:
        return resp.read()


def is_psx_symbol(ticker: str) -> bool:
    clean = (ticker or "").strip().upper()
    return clean.endswith(".KA") or clean in PSX_COMPANY_NAMES


def _clean_psx_code(ticker: str) -> str:
    clean = (ticker or "").strip().upper()
    return clean[:-3] if clean.endswith(".KA") else clean


def _fmt_num(val, suffix: str = "", prefix: str = "", decimals: int = 2, scale: float = 1.0) -> str:
    if val is None or val == "":
        return "N/A"
    try:
        num = float(val) * scale
        if num != num:  # NaN check
            return "N/A"
        return f"{prefix}{num:,.{decimals}f}{suffix}"
    except Exception:
        return "N/A"


def _get_psx_quote_row(symbol: str) -> dict:
    """Safely fetch a single row dict from psxdata.quote(symbol)."""
    try:
        df = psxdata.quote(symbol)
        if df is not None and not df.empty:
            return df.iloc[0].to_dict()
    except Exception:
        pass
    return {}


def get_psx_ohlcv_df(ticker: str, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    """
    Fetch historical OHLCV bars for a PSX symbol via psxdata.stocks(symbol),
    sorted chronologically by date with clean numeric columns.
    """
    symbol = _clean_psx_code(ticker)
    if not symbol:
        return pd.DataFrame()
    try:
        kwargs = {}
        if start:
            kwargs["start"] = start
        if end:
            kwargs["end"] = end
        raw_df = psxdata.stocks(symbol, **kwargs)
        if raw_df is None or raw_df.empty:
            return pd.DataFrame()

        df = raw_df.copy()
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"], errors="coerce")
            df = df.dropna(subset=["date"]).sort_values("date").set_index("date")
        elif not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index, errors="coerce")
            df = df[df.index.notna()].sort_index()
        else:
            df = df.sort_index()

        if start:
            df = df[df.index >= pd.to_datetime(start)]
        if end:
            df = df[df.index <= pd.to_datetime(end)]

        for col in ("open", "high", "low", "close", "volume"):
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        if "close" not in df.columns:
            return pd.DataFrame()

        df = df.dropna(subset=["close"])
        return df
    except Exception:
        return pd.DataFrame()


def _fetch_psx_portal_snapshot(ticker: str) -> str:
    """Fetch PSX market snapshot via psxdata (quote + latest OHLCV row)."""
    symbol = _clean_psx_code(ticker)
    company_name = PSX_COMPANY_NAMES.get(symbol, symbol)
    today_str = datetime.now().strftime("%d %b %Y")

    q = _get_psx_quote_row(symbol)
    hist_df = get_psx_ohlcv_df(symbol)

    price = None
    day_low = None
    day_high = None
    volume = None
    last_ts = "N/A"
    change_str = "N/A"

    if not hist_df.empty:
        last_row = hist_df.iloc[-1]
        last_ts = hist_df.index[-1].strftime("%Y-%m-%d")
        price = float(last_row["close"]) if pd.notna(last_row.get("close")) else None
        day_low = float(last_row["low"]) if "low" in last_row and pd.notna(last_row["low"]) else None
        day_high = float(last_row["high"]) if "high" in last_row and pd.notna(last_row["high"]) else None
        volume = int(float(last_row["volume"])) if "volume" in last_row and pd.notna(last_row["volume"]) else None

        if len(hist_df) >= 2 and price is not None:
            prev_close = float(hist_df["close"].iloc[-2])
            if prev_close:
                diff = price - prev_close
                pct = (diff / prev_close) * 100.0
                change_str = f"PKR {diff:+.2f} ({pct:+.2f}%) vs Prev Close PKR {prev_close:,.2f}"

    if price is None and q:
        for k in ("price", "last", "close", "current_price"):
            if k in q and pd.notna(q[k]):
                try:
                    price = float(q[k])
                    break
                except Exception:
                    pass

    range_52w_str = "N/A"
    if not hist_df.empty:
        one_yr_df = hist_df.tail(252)
        if "low" in one_yr_df.columns and "high" in one_yr_df.columns:
            low_52w = one_yr_df["low"].dropna().min()
            high_52w = one_yr_df["high"].dropna().max()
            if pd.notna(low_52w) and pd.notna(high_52w):
                range_52w_str = f"PKR {float(low_52w):,.2f} - PKR {float(high_52w):,.2f}"

    price_out = f"PKR {price:,.2f}" if price is not None else "N/A"
    day_range_str = (
        f"PKR {day_low:,.2f} - PKR {day_high:,.2f}"
        if (day_low is not None and day_high is not None)
        else "N/A"
    )
    vol_out = f"{volume:,}" if volume is not None else "N/A"
    pe_out = _fmt_num(q.get("pe_ratio"), suffix="x") if q else "N/A"
    mcap_out = _fmt_num(q.get("market_cap"), prefix="PKR ") if q else "N/A"
    avg30_out = _fmt_num(q.get("volume_avg_30d"), decimals=0) if q else "N/A"
    listed_in = str(q.get("listed_in")) if q.get("listed_in") else "N/A"

    return (
        f"[VERIFIED_TOOL_OUTPUT | STRICT_GROUNDING_REQUIRED]\n"
        f"Today's Date: {today_str}\n"
        f"Source: psxdata (PSX Market Data Library)\n"
        f"Ticker: {symbol}.KA | Company: {company_name} | Currency: PKR\n"
        f"Latest/Close Price: {price_out}\n"
        f"Change: {change_str}\n"
        f"Day/Latest Bar Range: {day_range_str}\n"
        f"Approx 52-Week Range (Last 252 Bars): {range_52w_str}\n"
        f"Volume: {vol_out} | 30-Day Avg Volume: {avg30_out}\n"
        f"P/E Ratio: {pe_out}\n"
        f"Market Cap: {mcap_out}\n"
        f"Listed Indices: {listed_in}\n"
        f"Data Timestamp: {last_ts}"
    )


def _fetch_us_yahoo_snapshot(ticker: str) -> str:
    """Fetch verified live USA equity market snapshot strictly from Yahoo Finance."""
    clean = (ticker or "").strip().upper()
    today_str = datetime.now().strftime("%d %b %Y")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(clean)}?interval=1d&range=5d"
    try:
        raw = _http_get(url, timeout=10)
        data = json.loads(raw.decode("utf-8", errors="ignore"))
        result = ((data.get("chart") or {}).get("result") or [None])[0]
        if not result:
            return (
                f"[VERIFIED_TOOL_OUTPUT | STRICT_GROUNDING_REQUIRED]\n"
                f"Today's Date: {today_str}\n"
                f"Ticker: {clean} | Status: N/A (No data returned by Yahoo Finance)."
            )

        meta = result.get("meta") or {}
        price = meta.get("regularMarketPrice")
        prev_close = meta.get("chartPreviousClose") or meta.get("previousClose")
        day_high = meta.get("regularMarketDayHigh")
        day_low = meta.get("regularMarketDayLow")
        high_52w = meta.get("fiftyTwoWeekHigh")
        low_52w = meta.get("fiftyTwoWeekLow")
        volume = meta.get("regularMarketVolume")
        currency = meta.get("currency", "USD")
        exchange = meta.get("fullExchangeName") or meta.get("exchangeName", "US Market")
        short_name = meta.get("shortName") or meta.get("longName") or clean
        market_time = meta.get("regularMarketTime")
        ts_str = (
            datetime.fromtimestamp(market_time, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            if market_time
            else f"{today_str} (Latest session)"
        )

        change_str = "N/A"
        if price is not None and prev_close:
            diff = float(price) - float(prev_close)
            pct = (diff / float(prev_close)) * 100.0
            change_str = f"{currency} {diff:+.2f} ({pct:+.2f}%) vs Prev Close {currency} {float(prev_close):,.2f}"

        return (
            f"[VERIFIED_TOOL_OUTPUT | STRICT_GROUNDING_REQUIRED]\n"
            f"Today's Date: {today_str}\n"
            f"Source: Yahoo Finance US Market Feed (https://finance.yahoo.com/quote/{clean})\n"
            f"Ticker: {clean} | Company: {short_name} | Exchange: {exchange} | Currency: {currency}\n"
            f"Latest/Close Price: {currency} {float(price):,.2f}\n"
            f"Change: {change_str}\n"
            f"Day Range: {currency} {float(day_low or 0):,.2f} - {currency} {float(day_high or 0):,.2f}\n"
            f"52-Week Range: {currency} {float(low_52w or 0):,.2f} - {currency} {float(high_52w or 0):,.2f}\n"
            f"Volume: {int(volume):,}\n"
            f"Data Timestamp: {ts_str}"
        )
    except Exception as exc:
        return (
            f"[VERIFIED_TOOL_OUTPUT | STRICT_GROUNDING_REQUIRED]\n"
            f"Today's Date: {today_str}\n"
            f"Ticker: {clean} | Status: N/A (Yahoo Finance lookup error: {exc})."
        )


def fetch_stock_snapshot(ticker: str) -> str:
    """
    Unified market snapshot router:
    - Routes Pakistan Stock Exchange (.KA) tickers strictly to psxdata.
    - Routes US tickers strictly to Yahoo Finance.
    """
    clean = (ticker or "").strip().upper()
    if not clean:
        return "No ticker provided."
    if is_psx_symbol(clean):
        return _fetch_psx_portal_snapshot(clean)
    return _fetch_us_yahoo_snapshot(clean)


def fetch_psx_historical_performance(ticker: str, start_year: int = 2020, end_year: int = 2026) -> str:
    """
    Fetch multi-year historical annual summary (Start Close, End Close, Avg Close, Year Low, Year High, Return %)
    for Pakistan PSX (.KA) stocks via psxdata.stocks().
    """
    symbol = _clean_psx_code(ticker)
    company_name = PSX_COMPANY_NAMES.get(symbol, symbol)
    today_str = datetime.now().strftime("%d %b %Y")
    if not symbol:
        return "No ticker provided."

    s_year = max(2015, min(int(start_year or 2020), 2026))
    e_year = max(s_year, min(int(end_year or 2026), 2026))

    df = get_psx_ohlcv_df(symbol, start=f"{s_year}-01-01", end=f"{e_year}-12-31")
    if df.empty:
        return (
            f"[VERIFIED_HISTORICAL_OUTPUT | STRICT_GROUNDING_REQUIRED]\n"
            f"Today's Date: {today_str}\n"
            f"Ticker: {symbol}.KA ({company_name}) | Currency: PKR\n"
            f"Status: N/A — No historical bars returned by psxdata for {s_year}-{e_year}."
        )

    df = df.copy()
    df["Year"] = df.index.year
    lines = [
        "[VERIFIED_HISTORICAL_OUTPUT | STRICT_GROUNDING_REQUIRED]",
        f"Today's Date: {today_str} | Source: psxdata Historical Daily Bars (Unadjusted for splits/bonus)",
        f"Ticker: {symbol}.KA ({company_name}) | Currency: PKR | Period: {s_year}-{e_year}",
        "Year | Trading Days | Start Close | End Close | Avg Close | Year Low | Year High | Annual Return %",
    ]
    for yr, grp in df.groupby("Year"):
        start_px = float(grp["close"].iloc[0])
        end_px = float(grp["close"].iloc[-1])
        avg_px = float(grp["close"].mean())
        low_px = float(grp["low"].min()) if "low" in grp and grp["low"].notna().any() else float(grp["close"].min())
        high_px = float(grp["high"].max()) if "high" in grp and grp["high"].notna().any() else float(grp["close"].max())
        ret_pct = ((end_px / start_px) - 1.0) * 100.0 if start_px else 0.0
        lines.append(
            f"{yr} | {len(grp)} | PKR {start_px:,.2f} | PKR {end_px:,.2f} | PKR {avg_px:,.2f} | PKR {low_px:,.2f} | PKR {high_px:,.2f} | {ret_pct:+.2f}%"
        )
    return "\n".join(lines)


def fetch_us_historical_performance(ticker: str, start_year: int = 2020, end_year: int = 2026) -> str:
    """
    Fetch multi-year historical annual summary (Start Close, End Close, Average Close, Year Low, Year High, Return %)
    for USA stocks from Yahoo Finance (2015 to 2026), or routes PSX (.KA) stocks to psxdata.
    """
    clean = (ticker or "").strip().upper()
    today_str = datetime.now().strftime("%d %b %Y")
    if not clean:
        return "No ticker provided."

    if is_psx_symbol(clean):
        return fetch_psx_historical_performance(clean, start_year=start_year, end_year=end_year)

    s_year = max(2015, min(int(start_year or 2020), 2026))
    e_year = max(s_year, min(int(end_year or 2026), 2026))

    try:
        hist = yf.Ticker(clean).history(start=f"{s_year}-01-01", end=f"{e_year}-12-31", interval="1d", auto_adjust=False)
        if hist is None or hist.empty:
            return f"[VERIFIED_HISTORICAL_OUTPUT]\nTicker: {clean} | Status: N/A — No historical bars returned by Yahoo Finance for {s_year}-{e_year}."

        df = hist[["Close", "High", "Low"]].dropna(subset=["Close"]).copy()
        df["Year"] = df.index.year
        lines = [
            "[VERIFIED_HISTORICAL_OUTPUT | STRICT_GROUNDING_REQUIRED]",
            f"Today's Date: {today_str} | Source: Yahoo Finance Historical Daily Bars (https://finance.yahoo.com/quote/{clean}/history)",
            f"Ticker: {clean} | Currency: USD | Period: {s_year}-{e_year}",
            "Year | Trading Days | Start Close | End Close | Avg Close | Year Low | Year High | Annual Return %",
        ]
        for yr, grp in df.groupby("Year"):
            start_px = float(grp["Close"].iloc[0])
            end_px = float(grp["Close"].iloc[-1])
            avg_px = float(grp["Close"].mean())
            low_px = float(grp["Low"].min()) if "Low" in grp else float(grp["Close"].min())
            high_px = float(grp["High"].max()) if "High" in grp else float(grp["Close"].max())
            ret_pct = ((end_px / start_px) - 1.0) * 100.0 if start_px else 0.0
            lines.append(
                f"{yr} | {len(grp)} | USD {start_px:,.2f} | USD {end_px:,.2f} | USD {avg_px:,.2f} | USD {low_px:,.2f} | USD {high_px:,.2f} | {ret_pct:+.2f}%"
            )
        return "\n".join(lines)
    except Exception as exc:
        return f"[VERIFIED_HISTORICAL_OUTPUT]\nTicker: {clean} | Status: N/A (Yahoo Finance historical lookup error: {exc})."


def get_ratios_payload(ticker: str) -> dict:
    """
    Structured financial ratios dict for UI rendering.
    - US stocks: populated from Yahoo Finance info.
    - PSX (.KA) stocks: populated strictly from verified psxdata.quote() fields; unavailable fields remain 'N/A'.
    """
    clean = (ticker or "").strip().upper()
    empty = {
        "ticker": clean,
        "company": clean,
        "source_label": "psxdata (PSX)" if is_psx_symbol(clean) else "Yahoo Finance",
        "currency": "PKR" if is_psx_symbol(clean) else "USD",
        "eps": "N/A",
        "book_value": "N/A",
        "payout_ratio": "N/A",
        "gross_margin": "N/A",
        "net_margin": "N/A",
        "pe_ratio": "N/A",
        "pb_ratio": "N/A",
        "ps_ratio": "N/A",
        "div_yield": "N/A",
        "roe": "N/A",
        "roa": "N/A",
        "current_ratio": "N/A",
        "debt_to_equity": "N/A",
        "interest_cover": "N/A",
    }
    if not clean:
        return empty

    if is_psx_symbol(clean):
        sym = _clean_psx_code(clean)
        empty["company"] = PSX_COMPANY_NAMES.get(sym, sym)
        empty["ticker"] = f"{sym}.KA"
        q = _get_psx_quote_row(sym)
        if q:
            if pd.notna(q.get("pe_ratio")):
                empty["pe_ratio"] = _fmt_num(q.get("pe_ratio"), suffix="x")
            if pd.notna(q.get("dividend_yield")):
                empty["div_yield"] = _fmt_num(q.get("dividend_yield"), suffix="%")
            if pd.notna(q.get("eps")):
                empty["eps"] = _fmt_num(q.get("eps"), prefix="PKR ")
            if pd.notna(q.get("book_value")):
                empty["book_value"] = _fmt_num(q.get("book_value"), prefix="PKR ")
            if pd.notna(q.get("payout_ratio")):
                empty["payout_ratio"] = _fmt_num(q.get("payout_ratio"), suffix="%")
            if pd.notna(q.get("gross_margin")):
                empty["gross_margin"] = _fmt_num(q.get("gross_margin"), suffix="%")
            if pd.notna(q.get("net_margin")):
                empty["net_margin"] = _fmt_num(q.get("net_margin"), suffix="%")
            if pd.notna(q.get("pb_ratio")):
                empty["pb_ratio"] = _fmt_num(q.get("pb_ratio"), suffix="x")
            if pd.notna(q.get("ps_ratio")):
                empty["ps_ratio"] = _fmt_num(q.get("ps_ratio"), suffix="x")
            if pd.notna(q.get("roe")):
                empty["roe"] = _fmt_num(q.get("roe"), suffix="%")
            if pd.notna(q.get("roa")):
                empty["roa"] = _fmt_num(q.get("roa"), suffix="%")
            if pd.notna(q.get("current_ratio")):
                empty["current_ratio"] = _fmt_num(q.get("current_ratio"), suffix="x")
            if pd.notna(q.get("debt_to_equity")):
                empty["debt_to_equity"] = _fmt_num(q.get("debt_to_equity"), suffix="x")
            if pd.notna(q.get("interest_cover")):
                empty["interest_cover"] = _fmt_num(q.get("interest_cover"), suffix="x")
        return empty

    try:
        info = yf.Ticker(clean).info or {}
        curr = info.get("currency") or "USD"
        roe_raw = info.get("returnOnEquity")
        roa_raw = info.get("returnOnAssets")
        gm_raw = info.get("grossMargins")
        nm_raw = info.get("profitMargins")
        pr_raw = info.get("payoutRatio")
        dy_raw = info.get("dividendYield")
        dte_raw = info.get("debtToEquity")

        return {
            "ticker": clean,
            "company": info.get("shortName") or info.get("longName") or clean,
            "source_label": "Yahoo Finance",
            "currency": curr,
            "eps": _fmt_num(info.get("trailingEps"), prefix=f"{curr} "),
            "book_value": _fmt_num(info.get("bookValue"), prefix=f"{curr} "),
            "payout_ratio": _fmt_num(pr_raw, suffix="%", scale=100.0) if pr_raw is not None else "N/A",
            "gross_margin": _fmt_num(gm_raw, suffix="%", scale=100.0) if gm_raw is not None else "N/A",
            "net_margin": _fmt_num(nm_raw, suffix="%", scale=100.0) if nm_raw is not None else "N/A",
            "pe_ratio": _fmt_num(info.get("trailingPE"), suffix="x"),
            "pb_ratio": _fmt_num(info.get("priceToBook"), suffix="x"),
            "ps_ratio": _fmt_num(info.get("priceToSalesTrailing12Months"), suffix="x"),
            "div_yield": _fmt_num(dy_raw, suffix="%", scale=100.0) if dy_raw is not None else "N/A",
            "roe": _fmt_num(roe_raw, suffix="%", scale=100.0) if roe_raw is not None else "N/A",
            "roa": _fmt_num(roa_raw, suffix="%", scale=100.0) if roa_raw is not None else "N/A",
            "current_ratio": _fmt_num(info.get("currentRatio"), suffix="x"),
            "debt_to_equity": _fmt_num(float(dte_raw) / 100.0, suffix="x") if dte_raw is not None else "N/A",
            "interest_cover": "N/A",
        }
    except Exception:
        return empty


def get_payouts_payload(ticker: str) -> dict:
    """
    Structured payouts & dividends dict for UI rendering.
    - US stocks: Yahoo Finance dividend summary & recent payout history.
    - PSX (.KA) stocks: pulls verified dividend yield from psxdata.quote(); unverified history/DPS fields remain 'N/A'.
    """
    clean = (ticker or "").strip().upper()
    empty = {
        "ticker": clean,
        "company": clean,
        "source_label": "psxdata (PSX)" if is_psx_symbol(clean) else "Yahoo Finance",
        "currency": "PKR" if is_psx_symbol(clean) else "USD",
        "latest_dps": "N/A",
        "div_yield": "N/A",
        "payout_ratio": "N/A",
        "last_date": "N/A",
        "history_rows": [],
    }
    if not clean:
        return empty

    if is_psx_symbol(clean):
        sym = _clean_psx_code(clean)
        empty["company"] = PSX_COMPANY_NAMES.get(sym, sym)
        empty["ticker"] = f"{sym}.KA"
        q = _get_psx_quote_row(sym)
        if q and pd.notna(q.get("dividend_yield")):
            empty["div_yield"] = _fmt_num(q.get("dividend_yield"), suffix="%")
        return empty

    try:
        t_obj = yf.Ticker(clean)
        info = t_obj.info or {}
        curr = info.get("currency") or "USD"
        divs = t_obj.dividends
        rows = []
        latest_dps = "N/A"
        last_date = "N/A"
        if divs is not None and not divs.empty:
            tail_divs = divs.tail(8).iloc[::-1]
            for idx, val in tail_divs.items():
                dt_str = idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx)[:10]
                amt_str = f"{curr} {float(val):,.4f}"
                rows.append({
                    "Date / Period": dt_str,
                    "Payout Details": f"Cash Dividend: {amt_str}",
                    "Book Closure / Notes": "Ex-Dividend Date",
                })
            latest_dps = rows[0]["Payout Details"].replace("Cash Dividend: ", "")
            last_date = rows[0]["Date / Period"]

        pr_raw = info.get("payoutRatio")
        dy_raw = info.get("dividendYield")
        return {
            "ticker": clean,
            "company": info.get("shortName") or info.get("longName") or clean,
            "source_label": "Yahoo Finance",
            "currency": curr,
            "latest_dps": latest_dps,
            "div_yield": _fmt_num(dy_raw, suffix="%", scale=100.0) if dy_raw is not None else "N/A",
            "payout_ratio": _fmt_num(pr_raw, suffix="%", scale=100.0) if pr_raw is not None else "N/A",
            "last_date": last_date,
            "history_rows": rows,
        }
    except Exception:
        return empty


def fetch_ratios_and_payouts(ticker: str) -> str:
    """Agent tool returning verified financial ratios & dividend/payout data without guessing missing fields."""
    clean = (ticker or "").strip().upper()
    today_str = datetime.now().strftime("%d %b %Y")
    r = get_ratios_payload(clean)
    p = get_payouts_payload(clean)
    return (
        f"[VERIFIED_FUNDAMENTALS_OUTPUT | STRICT_GROUNDING_REQUIRED]\n"
        f"Today's Date: {today_str} | Ticker: {r['ticker']} ({r['company']}) | Source: {r['source_label']}\n"
        f"EPS: {r['eps']} | Book Value/Share: {r['book_value']} | Cash Payout Ratio: {r['payout_ratio']}\n"
        f"Gross Margin: {r['gross_margin']} | Net Margin: {r['net_margin']}\n"
        f"P/E: {r['pe_ratio']} | P/B: {r['pb_ratio']} | P/S: {r['ps_ratio']} | Dividend Yield: {r['div_yield']}\n"
        f"ROE: {r['roe']} | ROA: {r['roa']} | Current Ratio: {r['current_ratio']} | Debt/Equity: {r['debt_to_equity']} | Interest Cover: {r['interest_cover']}\n"
        f"Latest Dividend: {p['latest_dps']} | Last Payout Date: {p['last_date']} | Recent Payouts Count: {len(p['history_rows'])}"
    )


def fetch_financial_news(query: str, max_results: int = 4) -> str:
    """
    Market-aware news fetcher:
    - For PSX / Pakistan companies: pulls real Pakistani business headlines.
    - For US companies: pulls Yahoo Finance RSS / search headlines.
    """
    clean_query = (query or "").strip()
    today_str = datetime.now().strftime("%d %b %Y")
    if not clean_query:
        return "No search query provided."

    limit = max(1, min(int(max_results or 4), 6))
    items = []

    upper_q = clean_query.upper()
    psx_match = None
    for code, full_name in PSX_COMPANY_NAMES.items():
        if re.search(rf"\b{re.escape(code)}(?:\.KA)?\b", upper_q) or full_name.upper() in upper_q:
            psx_match = (code, full_name)
            break

    is_pk_query = bool(psx_match) or (".KA" in upper_q) or ("PSX" in upper_q) or ("PAKISTAN" in upper_q)

    if is_pk_query:
        search_term = (
            f'"{psx_match[1]}" (profit OR earnings OR revenue OR dividend OR PSX OR Pakistan) -TradingView -Investify'
            if psx_match
            else f"{clean_query} PSX Pakistan stock market -TradingView -Investify"
        )
        try:
            gnews_url = (
                "https://news.google.com/rss/search?q="
                + urllib.parse.quote(search_term)
                + "&hl=en-PK&gl=PK&ceid=PK:en"
            )
            xml_bytes = _http_get(gnews_url, timeout=9)
            root = ET.fromstring(xml_bytes)
            for node in root.findall(".//item"):
                title = (node.findtext("title") or "").strip()
                link = (node.findtext("link") or "").strip()
                pub_date = (node.findtext("pubDate") or "").strip()
                if not title:
                    continue
                if any(skip in title.lower() for skip in ("share price today", "stock price and chart")):
                    continue
                items.append(f"- [{title}]({link}) ({pub_date or 'Date not listed'})")
                if len(items) >= limit:
                    break
        except Exception:
            pass

        if items:
            return f"[VERIFIED_NEWS_OUTPUT | Today: {today_str}]\nSource: Pakistan Financial News Feed (PK)\n" + "\n".join(items)
        return f"[VERIFIED_NEWS_OUTPUT | Today: {today_str}]\nStatus: N/A — No verified recent Pakistan business news articles were returned for '{clean_query}'. Do NOT invent news."

    try:
        rss_url = (
            "https://feeds.finance.yahoo.com/rss/2.0/headline?s="
            + urllib.parse.quote(clean_query)
            + "&region=US&lang=en-US"
        )
        xml_bytes = _http_get(rss_url, timeout=8)
        root = ET.fromstring(xml_bytes)
        for node in root.findall(".//item")[:limit]:
            title = (node.findtext("title") or "").strip()
            link = (node.findtext("link") or "").strip()
            pub_date = (node.findtext("pubDate") or "").strip()
            if title:
                items.append(f"- [{title}]({link}) ({pub_date or 'Date not listed'})")
    except Exception:
        pass

    if not items:
        try:
            search_url = (
                "https://query1.finance.yahoo.com/v1/finance/search?q="
                + urllib.parse.quote(clean_query)
                + f"&newsCount={limit}&quotesCount=0"
            )
            data = json.loads(_http_get(search_url, timeout=8).decode("utf-8", errors="ignore"))
            for news in (data.get("news") or [])[:limit]:
                title = (news.get("title") or "").strip()
                link = (news.get("link") or "").strip()
                publisher = (news.get("publisher") or "Yahoo Finance").strip()
                if title:
                    items.append(f"- [{title}]({link}) ({publisher})")
        except Exception as exc:
            return f"[VERIFIED_NEWS_OUTPUT | Today: {today_str}]\nStatus: N/A — US news lookup unavailable ({exc}). Do NOT invent news."

    if not items:
        return f"[VERIFIED_NEWS_OUTPUT | Today: {today_str}]\nStatus: N/A — No recent US news items found for '{clean_query}'. Do NOT invent news."

    return f"[VERIFIED_NEWS_OUTPUT | Today: {today_str}]\nSource: Yahoo Finance US News Feed\n" + "\n".join(items)


def build_financial_agents(model_id=DEFAULT_MODEL):
    current_date_str = datetime.now().strftime("%B %d, %Y")
    current_year_str = str(datetime.now().year)

    strict_grounding_rules = [
        f"TODAY'S REAL-WORLD DATE IS {current_date_str} (Year {current_year_str}).",
        "ZERO-HALLUCINATION POLICY: You are strictly forbidden from using pre-training memory for stock prices, ratios, market caps, payouts, dates, or historical averages.",
        "Every single number, price, range, ratio, volume, payout, date, and URL in your output MUST come verbatim from a tool called in THIS session.",
        "ONLY call tools explicitly provided in your tool list.",
        "If any ratio, payout, or historical metric is 'N/A' in the tool output, output 'N/A' explicitly—never guess or invent figures.",
        "NEVER label any 2024 or 2025 timestamp as 'Latest' or 'Current'.",
    ]

    unadjusted_bar_rule = (
        "CORPORATE ACTION / SPLIT CAUTION: If historical annual returns show an abrupt "
        "single-year price drop of 40% or more (e.g., PKR 619.79 to PKR 170.88), explicitly "
        "note that psxdata.stocks() returns unadjusted historical bars, so sharp drops "
        "may reflect a stock split, bonus share issue, or rights adjustment rather than "
        "an actual investor loss unless confirmed by news/filings."
    )

    web_agent = Agent(
        name="Financial News Researcher",
        role="Retrieve strictly verified, dated company headlines from Pakistan news feeds for PSX (.KA) and Yahoo Finance for US stocks.",
        model=Groq(id=model_id, temperature=0.0),
        tools=[fetch_financial_news],
        instructions=[
            *strict_grounding_rules,
            "Always call fetch_financial_news with the exact company name or ticker.",
            "For PSX (.KA) stocks, query using the Pakistani company name/ticker so Pakistan business news is returned.",
            "List ONLY actual article titles, links, and dates returned by fetch_financial_news.",
            "Do NOT call any price, ratio, or historical performance tools—focus strictly on news.",
            "If fetch_financial_news returns N/A or no articles, say 'No verified recent news articles were returned by the live feed'—do NOT summarize from memory.",
        ],
        markdown=True,
    )

    stock_agent = Agent(
        name="Stock Data Analyst",
        role="Retrieve verified real-time prices, financial ratios, payouts, and 2020–2026 historical performance.",
        model=Groq(id=model_id, temperature=0.0),
        tools=[
            fetch_stock_snapshot,
            fetch_ratios_and_payouts,
            fetch_us_historical_performance,
            YFinanceTools(
                enable_stock_price=False,
                enable_company_info=True,
                enable_stock_fundamentals=True,
                enable_analyst_recommendations=True,
                enable_company_news=False,
                enable_historical_prices=False,
            ),
        ],
        instructions=[
            *strict_grounding_rules,
            "ALWAYS call fetch_stock_snapshot first for EVERY ticker mentioned (both US tickers and PSX '.KA' tickers).",
            "Call fetch_ratios_and_payouts when ratios, valuation, margins, dividends, or payouts are discussed.",
            "Whenever past years (2015–2026) or multi-year performance are requested, ALSO call fetch_us_historical_performance(ticker, start_year, end_year).",
            "NEVER call YFinanceTools for Pakistan PSX ('.KA') stocks.",
            "Present numbers in clean Markdown tables with exact currency (PKR for PSX, USD for US) and 'N/A' where unavailable.",
        ],
        markdown=True,
    )

    risk_agent = Agent(
        name="Risk & Sentiment Analyst",
        role="Evaluate range position, balance-sheet/payout sustainability, historical returns, and news sentiment strictly from verified tools.",
        model=Groq(id=model_id, temperature=0.0),
        tools=[fetch_stock_snapshot, fetch_ratios_and_payouts, fetch_us_historical_performance, fetch_financial_news],
        instructions=[
            *strict_grounding_rules,
            unadjusted_bar_rule,
            "Call fetch_stock_snapshot and fetch_financial_news (plus fetch_ratios_and_payouts / fetch_us_historical_performance as relevant) to ground your assessment in real data.",
            "Never recommend buying, selling, or executing any trade.",
        ],
        markdown=True,
    )

    finance_team = Team(
        name="Financial Intelligence Research Team",
        model=Groq(id=model_id, temperature=0.0),
        members=[web_agent, stock_agent, risk_agent],
        mode=TeamMode.broadcast,
        instructions=[
            *strict_grounding_rules,
            unadjusted_bar_rule,
            "Synthesize specialist outputs into ONE clean, non-repetitive institutional research brief.",
            "Use exact sections: ## Overview, ## Market Data, ## Ratios & Payouts, ## Historical Performance (2020-2026), ## Recent News & Catalysts, ## Risk & Sentiment, ## Data Sources & Limitations.",
            "STRICT MARKET SEPARATION: For Pakistan PSX (.KA) stocks, cite psxdata (PSX Market Data) and PK Business News—NEVER mention Yahoo Finance. For US stocks, cite ONLY Yahoo Finance—NEVER mention psxdata.",
            "End with: *Educational research only, not personalized investment advice.*",
        ],
        store_member_responses=True,
        show_members_responses=False,
        markdown=True,
    )

    return web_agent, stock_agent, risk_agent, finance_team


if __name__ == "__main__":
    if not os.getenv("GROQ_API_KEY"):
        raise SystemExit("Add GROQ_API_KEY to .env before running the agent.")
    print(fetch_ratios_and_payouts("SYS.KA"))
