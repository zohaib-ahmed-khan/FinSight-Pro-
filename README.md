<div align="center">

<img src="finsight_logo.jpg" alt="FinSight Pro Logo" width="110" />

# 📈 FinSight Pro
### Multi-Agent Financial Research Desk (USA + Pakistan PSX)

**Institutional-grade equity intelligence powered by autonomous AI specialists, live market telemetry, and one-click executive reporting.**

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Streamlit](https://img.shields.io/badge/Streamlit-HUD_UI-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io)
[![Agno](https://img.shields.io/badge/Agno-Multi--Agent_Framework-0D9488?style=for-the-badge)](https://github.com/agno-agi/agno)
[![Groq](https://img.shields.io/badge/Groq-Ultra--Fast_Inference-F59E0B?style=for-the-badge)](https://groq.com)
[![Yahoo Finance](https://img.shields.io/badge/Market_Data-USA_%2B_PSX-0284C7?style=for-the-badge)](https://finance.yahoo.com)

---

</div>

## 🌐 1. What Is FinSight Pro?

**FinSight Pro** is an end-to-end **Multi-Agent Equity Research Terminal** designed to analyze publicly traded companies across both **United States markets (NASDAQ / NYSE)** and the **Pakistan Stock Exchange (PSX — `.KA` tickers)**.

Instead of relying on a single generic AI prompt, FinSight Pro orchestrates a **4-role autonomous research desk**—three domain-focused specialist agents reporting to a lead Research Coordinator—paired with deterministic market charts, live tool-call audit logs, and instant PDF/Markdown executive report exports.

---

## 🎯 2. Why Was It Built? (The Problem)

Retail investors, financial analysts, and cross-border portfolio researchers face three major bottlenecks every day:

1. **Fragmented Research Workflow:** Checking fundamentals on one platform, scanning breaking news on another, and manually building peer comparisons wastes hours per ticker.
2. **Single-Prompt AI Hallucinations:** Asking a standard LLM *"Should I look at NVDA or SYS.KA?"* often produces outdated numbers, mixed currencies, or unverified claims with zero visibility into where the data came from.
3. **Lack of Cross-Market Coverage:** Most modern AI finance demos only support U.S. equities and ignore emerging markets like the **Pakistan Stock Exchange (PSX)**.

---

## ⚡ 3. Why FinSight Pro Is Different From Normal AI

| Dimension | Standard AI Chatbot (ChatGPT / Generic LLM) | FinSight Pro (Multi-Agent Research Desk) |
| :--- | :--- | :--- |
| **Architecture** | Single monolithic model answering everything at once | **3 Specialist Agents + 1 Lead Coordinator** dividing fundamentals, news, and risk |
| **Live Market Data** | Relies on static training memory or generic web snippets | Pulls live prices, valuation metrics, and moving averages (`MA20` / `MA50`) via **Yahoo Finance** |
| **Transparency & Audit** | "Black box" text with no proof of tool execution | Dedicated **Actual Agent Activity** tab exposing exact tool calls, arguments, and raw outputs |
| **Peer Comparison** | Often mixes incompatible metrics or currencies | Enforces **strict same-market peer matching** (USA vs USA, PSX vs PSX) with normalized `%` charts |
| **Deliverable Output** | Plain chat text you have to manually format | One-click **Executive PDF Report** (`FPDF2`) and **Markdown Research Note** |

---

## 💼 4. Real-World Use Cases & Business Impact

* **Equity Research Analysts & Boutique Desks:** Cut initial company screening and peer benchmarking time from hours to under 30 seconds with auditable sources.
* **Cross-Border & Diaspora Investors:** Track both U.S. tech/blue-chip leaders (`NVDA`, `AAPL`, `MSFT`, `JPM`) and top PSX equities (`SYS.KA`, `MEBL.KA`, `OGDC.KA`, `LUCK.KA`) inside one unified terminal.
* **FinTech & B2B SaaS Teams:** Serves as a production-ready blueprint for white-label wealth-tech assistants, automated client briefing generators, and compliant research copilots.
* **Finance Students & Educators:** Demonstrates how multi-agent orchestration, deterministic Python charting, and human-in-the-loop verification work together in real financial workflows.

---

## 🏗️ 5. System Architecture

```text
                  USER RESEARCH QUERY (Single Ticker or Same-Market A vs B)
                                             │
                                             ▼
                         ┌───────────────────────────────────────┐
                         │       AGNO TEAM COORDINATOR           │
                         │   (Task Routing & Report Synthesis)   │
                         └───────┬───────────┬───────────┬───────┘
                                 │           │           │
                 ┌───────────────┘           │           └───────────────┐
                 ▼                           ▼                           ▼
   ┌──────────────────────────┐ ┌──────────────────────────┐ ┌──────────────────────────┐
   │   STOCK DATA SPECIALIST  │ │     NEWS SPECIALIST      │ │ RISK & SENTIMENT ANALYST │
   │  • Live Price & Ratios   │ │  • Breaking Headlines    │ │  • Volatility & Downside │
   │  • Fundamentals & Trends │ │  • Source Dates & Links  │ │  • Market Tone & Catalysts│
   └─────────────┬────────────┘ └─────────────┬────────────┘ └─────────────┬────────────┘
                 │                            │                            │
                 └────────────────────────────┼────────────────────────────┘
                                              ▼
                     ┌─────────────────────────────────────────────────┐
                     │        SYNTHESIZED EXECUTIVE BRIEFING           │
                     │  • Live Tool-Call Audit Trail                   │
                     │  • Normalized % Comparison & MA20/MA50 Charts   │
                     │  • One-Click PDF & Markdown Report Export       │
                     └─────────────────────────────────────────────────┘

```

---

## ✨ 6. Key Features

* **Dual-Market Coverage (53+ Built-In Tickers + Custom Support):** Pre-loaded catalog of **23 major U.S. stocks** and **30 leading Pakistan (PSX) companies**, plus custom ticker input.
* **Smart Same-Market Peer Comparison:** Automatically pairs U.S. stocks with U.S. peers and PSX stocks with PSX peers, normalizing historical returns from `0%` on Day 1 for fair visual comparison.
* **Deterministic Market Charts:** Direct Python-to-Yahoo-Finance historical price charts with toggleable **20-day (MA20)** and **50-day (MA50)** moving averages.
* **Actual Agent Activity Inspector:** Full transparency into every specialist agent's sub-response, tool arguments, and truncated raw observations.
* **Executive Report Generator:** Exports clean, branded `.pdf` research reports and `.md` briefing notes in one click.
* **Secure API Key Handling:** Automatically loads `GROQ_API_KEY` from `.env` in the background while allowing optional override in the sidebar.

---

## 🚀 7. Quick Start (Run Locally)

### 1. Clone the Repository

```bash
git clone [https://github.com/YOUR_USERNAME/FinSight-Pro.git](https://github.com/YOUR_USERNAME/FinSight-Pro.git)
cd FinSight-Pro

```

### 2. Create & Activate a Virtual Environment

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

```

### 3. Install Dependencies

```bash
pip install -r requirements.txt

```

### 4. Configure Environment Variables

Create a `.env` file in the root directory (see `.env.example`):

```env
GROQ_API_KEY=your_groq_api_key_here

```

### 5. Launch the Terminal

```bash
streamlit run playground.py

```

---

## ⚠️ Disclaimer

> **Educational & Informational Use Only:** FinSight Pro is an AI-assisted financial research demonstration. Market figures, news feeds, and agent outputs may be delayed, incomplete, or inaccurate. Nothing generated by this application constitutes personalized investment, legal, or tax advice. Always verify data independently before making financial decisions.

---

**Engineered by Zohaib Ahmed Khan**

*Built with Agno • Groq • Streamlit • Yahoo Finance • FPDF2*
