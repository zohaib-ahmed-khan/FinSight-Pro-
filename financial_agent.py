import json
import os
import re
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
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


def _fetch_psx_portal_snapshot(ticker: str) -> str:
    """Fetch PSX market snapshot strictly from Sarmaaya.pk (current session only)."""
    symbol = _clean_psx_code(ticker)
    company_name = PSX_COMPANY_NAMES.get(symbol, symbol)
    now_dt = datetime.now()
    today_str = now_dt.strftime("%d %b %Y")
    current_year = str(now_dt.year)

    sarm_url = f"https://sarmaaya.pk/psx/company/{urllib.parse.quote(symbol)}"
    price = None
    change_str = "N/A"
    day_range_str = "N/A"
    range_52w_str = "N/A"
    vol_str = "N/A"
    pe_ratio = "N/A"
    market_cap = "N/A"
    last_ts = "N/A"

    try:
        html = _http_get(sarm_url, timeout=12).decode("utf-8", errors="ignore")
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))

        m_ts = re.search(r"(\d{1,2}\s+[A-Za-z]{3}\s+\d{1,2}:\d{2}\s*(?:AM|PM))\s+Day\s+range", text, re.I)
        if m_ts and current_year in m_ts.group(1):
            last_ts = f"{m_ts.group(1)} PKT"

        m_day = re.search(r"Day\s+range\s+([0-9,]+(?:\.[0-9]+)?)\s+([0-9,]+(?:\.[0-9]+)?)", text, re.I)
        if m_day:
            day_range_str = f"PKR {float(m_day.group(1).replace(',', '')):,.2f} - PKR {float(m_day.group(2).replace(',', '')):,.2f}"

        m_52w = re.search(r"52\s+week\s+range\s+([0-9,]+(?:\.[0-9]+)?)\s+([0-9,]+(?:\.[0-9]+)?)", text, re.I)
        if m_52w:
            range_52w_str = f"PKR {float(m_52w.group(1).replace(',', '')):,.2f} - PKR {float(m_52w.group(2).replace(',', '')):,.2f}"

        m_price = re.search(
            rf"{re.escape(symbol)}\s+share\s+price\s+today\s+is\s+(?:PKR|Rs\.?)\s*([0-9,]+(?:\.[0-9]+)?)",
            text,
            re.I,
        )
        if not m_price:
            m_price = re.search(r"current\s+share\s+price\s+is\s+(?:Rs\.?|PKR)\s*([0-9,]+(?:\.[0-9]+)?)", text, re.I)
        if m_price:
            price = float(m_price.group(1).replace(",", ""))

        m_vol = re.search(rf"Volume\s+traded\s+in\s+{re.escape(symbol)}\s+today\s+is\s+([0-9,]+)", text, re.I)
        if m_vol:
            vol_str = m_vol.group(1)

        m_chg = re.search(
            r"price\s+change\s+is\s+([+-]?[0-9,]+(?:\.[0-9]+)?)\s*\(\s*([+-]?[0-9,]+(?:\.[0-9]+)?)\s*%\s*\)",
            text,
            re.I,
        )
        if m_chg:
            change_str = f"PKR {float(m_chg.group(1).replace(',', '')):+.2f} ({float(m_chg.group(2).replace(',', '')):+.2f}%)"

        m_pe = re.search(r"Price\s+to\s+Earnings\s+([0-9]+(?:\.[0-9]+)?)", text, re.I)
        if m_pe:
            pe_ratio = m_pe.group(1)
    except Exception:
        pass

    price_out = f"PKR {price:,.2f}" if price is not None else "N/A"
    return (
        f"[VERIFIED_TOOL_OUTPUT | STRICT_GROUNDING_REQUIRED]\n"
        f"Today's Date: {today_str}\n"
        f"Source: Sarmaaya.pk ({sarm_url})\n"
        f"Ticker: {symbol}.KA | Company: {company_name} | Currency: PKR\n"
        f"Latest/Close Price: {price_out}\n"
        f"Change: {change_str}\n"
        f"Day Range: {day_range_str}\n"
        f"52-Week Range: {range_52w_str}\n"
        f"Volume: {vol_str}\n"
        f"P/E Ratio: {pe_ratio}\n"
        f"Market Cap: {market_cap}\n"
        f"Data Timestamp: {last_ts}\n"
        f"Historical Multi-Year Data (PSX): N/A (Only real-time snapshot is enabled for Pakistan PSX stocks)"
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
    - Routes Pakistan Stock Exchange (.KA) tickers strictly to Sarmaaya.pk.
    - Routes US tickers strictly to Yahoo Finance.
    """
    clean = (ticker or "").strip().upper()
    if not clean:
        return "No ticker provided."
    if is_psx_symbol(clean):
        return _fetch_psx_portal_snapshot(clean)
    return _fetch_us_yahoo_snapshot(clean)


def fetch_us_historical_performance(ticker: str, start_year: int = 2020, end_year: int = 2026) -> str:
    """
    Fetch multi-year historical annual summary (Start Close, End Close, Average Close, Year Low, Year High, Return %)
    for USA stocks from Yahoo Finance (2015 to 2026).
    For Pakistan PSX (.KA) stocks, returns N/A strictly (real-time snapshot only).
    """
    clean = (ticker or "").strip().upper()
    today_str = datetime.now().strftime("%d %b %Y")
    if not clean:
        return "No ticker provided."

    if is_psx_symbol(clean):
        symbol = _clean_psx_code(clean)
        company_name = PSX_COMPANY_NAMES.get(symbol, symbol)
        return (
            f"[VERIFIED_HISTORICAL_OUTPUT | STRICT_GROUNDING_REQUIRED]\n"
            f"Today's Date: {today_str}\n"
            f"Ticker: {symbol}.KA ({company_name}) | Currency: PKR\n"
            f"Status: N/A — Multi-year historical data is enabled for USA stocks only; PSX uses real-time Sarmaaya.pk snapshots.\n"
            f"INSTRUCTION: Write 'N/A' for PSX historical years. Never fabricate or guess past PSX prices."
        )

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
        "ZERO-HALLUCINATION POLICY: You are strictly forbidden from using pre-training memory for stock prices, ratios, market caps, dates, or historical averages.",
        "Every single number, price, range, ratio, volume, date, and URL in your output MUST come verbatim from a tool called in THIS session.",
        "For USA stocks, whenever past years (e.g., 2020–2026), historical averages, or multi-year trends are requested, call fetch_us_historical_performance.",
        "For Pakistan PSX (.KA) stocks, only real-time Sarmaaya.pk snapshots exist; if historical multi-year PSX prices or missing metrics are requested, output 'N/A' explicitly—never guess.",
        "NEVER label any 2024 or 2025 timestamp as 'Latest' or 'Current'.",
    ]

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
            "If fetch_financial_news returns N/A or no articles, say 'No verified recent news articles were returned by the live feed'—do NOT summarize from memory.",
        ],
        markdown=True,
    )

    stock_agent = Agent(
        name="Stock Data Analyst",
        role="Retrieve verified real-time prices for US and PSX stocks, plus multi-year historical data (2020–2026) for US stocks from Yahoo Finance.",
        model=Groq(id=model_id, temperature=0.0),
        tools=[
            fetch_stock_snapshot,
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
            "For US tickers, whenever the user asks about historical years (2015–2026), past averages, or multi-year performance, ALSO call fetch_us_historical_performance(ticker, start_year, end_year).",
            "NEVER call YFinanceTools for Pakistan PSX ('.KA') stocks—use ONLY fetch_stock_snapshot (Sarmaaya.pk) for '.KA' stocks.",
            "Present numbers in clean Markdown tables with exact currency (PKR for PSX, USD for US) and exact timestamp from the tool output.",
            "If any field is N/A in the tool output, write 'N/A'—never invent numbers.",
        ],
        markdown=True,
    )

    risk_agent = Agent(
        name="Risk & Sentiment Analyst",
        role="Evaluate price position within 52-week range, US multi-year return history, and news sentiment strictly from verified tool outputs without giving trade advice.",
        model=Groq(id=model_id, temperature=0.0),
        tools=[fetch_stock_snapshot, fetch_us_historical_performance, fetch_financial_news],
        instructions=[
            *strict_grounding_rules,
            "Call fetch_stock_snapshot and fetch_financial_news (and fetch_us_historical_performance for US stocks when historical context is requested) to ground your risk assessment in real data.",
            "Assess where the stock trades relative to its Day Range, 52-Week Range, and (for US stocks) historical annual returns ONLY if returned by the tools; otherwise mark as N/A.",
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
            "Synthesize specialist outputs into ONE clean, non-repetitive institutional research brief.",
            "Use exact sections: ## Overview, ## Market Data, ## Historical Performance (US Market 2020-2026), ## Recent News & Catalysts, ## Risk & Sentiment, ## Data Sources & Limitations.",
            "STRICT MARKET SEPARATION: For Pakistan PSX (.KA) stocks, cite ONLY Sarmaaya.pk and PK Business News—NEVER mention Yahoo Finance, and mark multi-year historical data as N/A. For US stocks, cite ONLY Yahoo Finance—NEVER mention Sarmaaya.pk.",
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
    print(fetch_us_historical_performance("NVDA", 2020, 2026))
