# importing libraries
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dotenv import load_dotenv
from agno.agent import Agent
from agno.models.groq import Groq
from agno.team import Team
from agno.team.mode import TeamMode
from agno.tools.yfinance import YFinanceTools

load_dotenv()

DEFAULT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")


def fetch_stock_snapshot(ticker: str) -> str:
    """Reliable live stock price, 52-week range, and market metadata fallback for Cloud deployments."""
    symbol = (ticker or "").strip().upper()
    if not symbol:
        return "No ticker provided."

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json",
    }

    # 1. Primary resilient endpoint: Yahoo Finance v8 Chart Meta (works reliably on cloud IPs)
    try:
        chart_url = (
            f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}"
            "?range=5d&interval=1d"
        )
        req = urllib.request.Request(chart_url, headers=headers)
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="ignore"))

        result = ((payload.get("chart") or {}).get("result") or [None])[0]
        if result:
            meta = result.get("meta") or {}
            price = meta.get("regularMarketPrice")
            prev_close = meta.get("chartPreviousClose") or meta.get("previousClose")
            high_52w = meta.get("fiftyTwoWeekHigh")
            low_52w = meta.get("fiftyTwoWeekLow")
            day_high = meta.get("regularMarketDayHigh")
            day_low = meta.get("regularMarketDayLow")
            volume = meta.get("regularMarketVolume")
            currency = meta.get("currency") or "USD"
            exchange = meta.get("fullExchangeName") or meta.get("exchangeName") or "Market"
            long_name = meta.get("longName") or meta.get("shortName") or symbol

            change_str = "N/A"
            if isinstance(price, (int, float)) and isinstance(prev_close, (int, float)) and prev_close:
                diff = price - prev_close
                pct = (diff / prev_close) * 100
                change_str = f"{diff:+.2f} ({pct:+.2f}%)"

            lines = [
                f"Company: {long_name} ({symbol})",
                f"Exchange / Currency: {exchange} | {currency}",
                f"Live / Latest Share Price: {price} {currency}",
                f"Change vs Previous Close: {change_str}",
                f"Day Range: {day_low} - {day_high} {currency}",
                f"52-Week Range: {low_52w} - {high_52w} {currency}",
                f"Latest Volume: {volume}",
                "Source: Yahoo Finance Market Feed",
            ]
            return "\n".join(lines)
    except Exception:
        pass

    # 2. Secondary fallback: Yahoo Finance quote/search endpoint
    try:
        search_url = (
            "https://query2.finance.yahoo.com/v1/finance/search?q="
            + urllib.parse.quote(symbol)
            + "&quotesCount=1&newsCount=0"
        )
        req = urllib.request.Request(search_url, headers=headers)
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        quotes = data.get("quotes") or []
        if quotes:
            q = quotes[0]
            return (
                f"Company: {q.get('longname') or q.get('shortname') or symbol} ({symbol})\n"
                f"Exchange: {q.get('exchDisp') or q.get('exchange')}\n"
                f"Sector / Industry: {q.get('sectorDisp', 'N/A')} / {q.get('industryDisp', 'N/A')}\n"
                "Note: Real-time quote feed temporarily throttled; basic profile retrieved."
            )
    except Exception as exc:
        return f"Unable to retrieve snapshot for {symbol}: {exc}"

    return f"No market snapshot found for {symbol}."


def fetch_financial_news(query: str, max_results: int = 4) -> str:
    """Lightweight news lookup using Yahoo Finance RSS / search API without lxml."""
    clean_query = (query or "").strip()
    if not clean_query:
        return "No search query provided."

    limit = max(1, min(int(max_results or 4), 6))
    items = []
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
    }

    # 1. Try Yahoo Finance RSS feed for query/ticker
    try:
        rss_url = (
            "https://feeds.finance.yahoo.com/rss/2.0/headline?s="
            + urllib.parse.quote(clean_query)
            + "&region=US&lang=en-US"
        )
        req = urllib.request.Request(rss_url, headers=headers)
        with urllib.request.urlopen(req, timeout=8) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        for node in root.findall(".//item")[:limit]:
            title = (node.findtext("title") or "").strip()
            link = (node.findtext("link") or "").strip()
            pub_date = (node.findtext("pubDate") or "").strip()
            if title:
                items.append(f"- [{title}]({link}) ({pub_date or 'Date not listed'})")
    except Exception:
        pass

    # 2. Fallback to Yahoo Finance JSON search if RSS is sparse
    if not items:
        try:
            search_url = (
                "https://query1.finance.yahoo.com/v1/finance/search?q="
                + urllib.parse.quote(clean_query)
                + f"&newsCount={limit}&quotesCount=0"
            )
            req = urllib.request.Request(search_url, headers=headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            for news in (data.get("news") or [])[:limit]:
                title = (news.get("title") or "").strip()
                link = (news.get("link") or "").strip()
                publisher = (news.get("publisher") or "Source").strip()
                if title:
                    items.append(f"- [{title}]({link}) ({publisher})")
        except Exception as exc:
            return f"News lookup unavailable right now: {exc}"

    if not items:
        return f"No recent news items found for '{clean_query}'."

    return "\n".join(items)


def build_financial_agents(model_id=DEFAULT_MODEL):
    web_agent = Agent(
        name="Financial News Researcher",
        role="Search recent company or market headlines and cite available links and dates.",
        model=Groq(id=model_id),
        tools=[fetch_financial_news],
        instructions=[
            "Call fetch_financial_news with concise queries (max 4 results).",
            "Give actual article titles, links, and dates/sources when returned.",
            "Say clearly when no usable results or dates are returned.",
            "Avoid invented articles, prices, statistics, or guaranteed predictions.",
            "Keep responses concise and clear.",
        ],
        markdown=True,
    )

    stock_agent = Agent(
        name="Stock Data Analyst",
        role="Use financial data tools to examine prices, fundamentals, and analyst estimates.",
        model=Groq(id=model_id),
        tools=[
            fetch_stock_snapshot,
            YFinanceTools(
                enable_stock_price=True,
                enable_company_info=True,
                enable_stock_fundamentals=True,
                enable_analyst_recommendations=True,
                enable_company_news=False,
                enable_historical_prices=False,
            ),
        ],
        instructions=[
            "Always call fetch_stock_snapshot first for reliable live price, daily change, and 52-week high/low.",
            "Then call YFinanceTools for fundamentals (P/E, Market Cap, EPS) if available.",
            "If YFinanceTools returns N/A or None for some fundamentals, present all retrieved metrics from fetch_stock_snapshot cleanly and note which extra fundamentals were unavailable.",
            "Identify ticker, currency, and exchange clearly.",
            "Use compact Markdown tables for comparable numbers.",
            "Explain finance terms simply in 1-2 lines for beginners.",
            "Keep responses concise to save token budget.",
        ],
        markdown=True,
    )

    risk_agent = Agent(
        name="Risk & Sentiment Analyst",
        role="Assess price context, news tone, and key downside risks without giving trade advice.",
        model=Groq(id=model_id),
        tools=[
            fetch_stock_snapshot,
            fetch_financial_news,
        ],
        instructions=[
            "Use fetch_stock_snapshot and fetch_financial_news to evaluate trend/volatility context, news sentiment tone, and main downside risks.",
            "Never recommend buying, selling, or executing any trade.",
            "State clearly when any data point is missing or incomplete.",
            "Keep output brief and structured.",
        ],
        markdown=True,
    )

    finance_team = Team(
        name="Financial Intelligence Research Team",
        model=Groq(id=model_id),
        members=[web_agent, stock_agent, risk_agent],
        mode=TeamMode.broadcast,
        instructions=[
            "Synthesize specialist findings into a concise, beginner-friendly research note.",
            "Include sections: Overview, Market Data, Recent News, Risk & Sentiment, Risks & Limitations, Sources.",
            "Use only evidence actually returned; never invent values or links.",
            "Do not recommend trades; report missing data honestly.",
            "End with: Educational research only, not personalized investment advice.",
        ],
        store_member_responses=True,
        show_members_responses=True,
        markdown=True,
    )

    return web_agent, stock_agent, risk_agent, finance_team


if __name__ == "__main__":
    if not os.getenv("GROQ_API_KEY"):
        raise SystemExit("Add GROQ_API_KEY to .env before running the agent.")
    _, _, _, team = build_financial_agents()
    team.print_response(
        "Short research note on NVDA: latest price, key metric, top news, main risk, and sources.",
        stream=True,
    )
