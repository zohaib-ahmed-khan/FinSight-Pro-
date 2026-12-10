<div align="center">

<p align="center">
  <img src="https://raw.githubusercontent.com/zohaib-ahmed-khan/FinSight-Pro-/main/Gemini_Generated_Image_debd8ydebd8ydebd.jpeg" alt="FinSight Pro Emblem" width="120" style="border-radius: 16px;" />
</p>

<h1>FinSight Pro</h1>
<p><strong>Multi-Agent Equity &amp; Financial Research Terminal &nbsp;•&nbsp; USA (NASDAQ / NYSE) + Pakistan (PSX)</strong></p>
<p><em>Autonomous specialist research orchestration, live market telemetry, normalized cross-peer analytics, and one-click executive PDF reporting.</em></p>

<p>
  <img src="https://img.shields.io/badge/Python-3.11-0F172A?style=for-the-badge&logo=python&logoColor=38BDF8" alt="Python 3.11" />
  <img src="https://img.shields.io/badge/Orchestration-Agno_Multi--Agent-042F2E?style=for-the-badge&logoColor=2DD4BF" alt="Agno" />
  <img src="https://img.shields.io/badge/Inference-Groq_LPU-1E1B4B?style=for-the-badge&logoColor=F59E0B" alt="Groq" />
  <img src="https://img.shields.io/badge/Market_Feed-Yahoo_Finance-082F49?style=for-the-badge&logoColor=34D399" alt="Yahoo Finance" />
  <img src="https://img.shields.io/badge/Reporting-FPDF2_Executive_Export-172554?style=for-the-badge&logoColor=60A5FA" alt="FPDF2" />
</p>

</div>

---

## ◈ 01 &nbsp;|&nbsp; Executive Overview

**FinSight Pro** is an institutional-grade **Multi-Agent Financial Research Desk** engineered to evaluate publicly listed equities across both **United States exchanges (NASDAQ / NYSE)** and the **Pakistan Stock Exchange (PSX — `.KA` tickers)** inside a single unified terminal.

Rather than relying on a single monolithic prompt, FinSight Pro deploys a **four-role autonomous research desk**—three domain-calibrated specialist agents supervised by a lead Synthesis Coordinator—paired with deterministic market charting, live tool-call audit trails, and instant executive PDF/Markdown report generation.

> **Core Thesis:** Financial research requires division of labor, verifiable market feeds, and strict peer-group normalization—not unverified chat summaries.

---

## ◈ 02 &nbsp;|&nbsp; The Market Gap &amp; Problem Statement

Analysts, cross-border investors, and wealth-tech teams routinely encounter three structural friction points:

* **Fragmented Intelligence Workflows:** Pulling valuation ratios on one terminal, tracking corporate news catalysts on another, and manually normalizing peer returns wastes hours per company.
* **Single-LLM Hallucination Risk:** Asking a standard conversational model to compare equities often yields stale figures, mixed currencies, or ungrounded claims with zero auditability.
* **Emerging Market Blind Spots:** Nearly all modern AI finance tools focus exclusively on U.S. equities while overlooking high-interest regional exchanges such as the **Pakistan Stock Exchange (PSX)**.

---

## ◈ 03 &nbsp;|&nbsp; Why FinSight Pro Outperforms Standard AI Chatbots

| Evaluation Criteria | Standard AI Chatbot (Generic LLM) | FinSight Pro (Multi-Agent Research Desk) |
| :--- | :--- | :--- |
| **Execution Architecture** | Single generalist model answering every dimension at once | **3 Specialist Agents + 1 Lead Coordinator** isolating fundamentals, news, and risk |
| **Market Data Grounding** | Relies on static training weights or generic web snippets | Queries live prices, ratios, and moving averages (`MA20` / `MA50`) directly via **Yahoo Finance** |
| **Auditability &amp; Trust** | "Black-box" prose with no visibility into data retrieval | Dedicated **Actual Agent Activity** inspector exposing exact tool calls, arguments, and raw outputs |
| **Peer Benchmarking** | Frequently mixes incompatible currencies and metrics | Enforces **strict same-market peer pairing** (USA vs. USA, PSX vs. PSX) with `0%`-indexed normalized charts |
| **Client-Ready Output** | Unformatted chat text requiring manual cleanup | One-click **Executive PDF Report** (`FPDF2`) and structured **Markdown Research Note** |

---

## ◈ 04 &nbsp;|&nbsp; Real-World Applications &amp; Commercial Value

* **Equity Research &amp; Advisory Desks:** Compresses initial company screening, news synthesis, and peer benchmarking from hours into seconds with verifiable tool logs.
* **Cross-Border &amp; Diaspora Portfolio Tracking:** Enables seamless analysis of U.S. technology and blue-chip leaders (`NVDA`, `AAPL`, `MSFT`, `JPM`) alongside flagship PSX equities (`SYS.KA`, `MEBL.KA`, `OGDC.KA`, `LUCK.KA`).
* **White-Label FinTech &amp; B2B SaaS Blueprint:** Demonstrates production patterns for wealth-management copilots, automated client research briefings, and compliant multi-agent orchestration.
* **Quantitative &amp; Academic Training:** Illustrates clean separation between **LLM reasoning** (narrative synthesis) and **deterministic Python execution** (historical price series and moving averages).

---

## ◈ 05 &nbsp;|&nbsp; Multi-Agent System Architecture

```text
               USER RESEARCH BRIEF (Single Equity or Same-Market A vs. B)
                                           │
                                           ▼
                      ┌─────────────────────────────────────────┐
                      │         AGNO TEAM COORDINATOR           │
                      │    (Task Delegation & Synthesis Desk)   │
                      └──────┬─────────────┬─────────────┬──────┘
                             │             │             │
              ┌──────────────┘             │             └──────────────┐
              ▼                            ▼                            ▼
┌───────────────────────────┐┌───────────────────────────┐┌───────────────────────────┐
│   STOCK DATA SPECIALIST   ││      NEWS SPECIALIST      ││ RISK & SENTIMENT ANALYST  │
│ ▸ Live Price & Valuation  ││ ▸ Breaking News & Filings ││ ▸ Volatility & Downside   │
│ ▸ Fundamentals & Ratios   ││ ▸ Timestamped Citations   ││ ▸ Catalyst & Tone Audit   │
└─────────────┬─────────────┘└─────────────┬─────────────┘└─────────────┬─────────────┘
              │                            │                            │
              └────────────────────────────┼────────────────────────────┘
                                           ▼
                  ┌─────────────────────────────────────────────────┐
                  │         SYNTHESIZED EXECUTIVE RESEARCH          │
                  │  ▸ Full Tool-Call & Observation Audit Log       │
                  │  ▸ Normalized % Peer Chart & MA20/MA50 Overlay  │
                  │  ▸ One-Click Branded PDF & Markdown Export      │
                  └─────────────────────────────────────────────────┘

```

---

## ◈ 06  |  Core Capabilities

* **Dual-Market Coverage (53+ Curated Tickers + Custom Input):** Built-in catalog of **23 major U.S. equities** and **30 leading Pakistan (PSX) companies**, plus custom ticker lookup.
* **Same-Market Peer Normalization:** Automatically restricts comparisons to peers within the same exchange (`USA vs. USA` or `PSX vs. PSX`) and indexes returns from `0.00%` on Day 1 for fair visual comparison.
* **Deterministic Technical Charting:** Direct Python-to-Yahoo-Finance historical price charts with toggleable **20-Day (MA20)** and **50-Day (MA50)** moving averages.
* **Transparent Evidence Inspector:** Displays every specialist agent's individual contribution alongside exact tool names, parameters, and truncated observations.
* **Executive Report Export:** Generates clean, branded `.pdf` research reports and `.md` briefing notes in a single click.
* **Zero-Exposure Key Management:** Silently reads `GROQ_API_KEY` from environment variables while supporting optional sidebar overrides.

---

## ◈ 07  |  Local Deployment Guide

### Step 1 — Clone the Repository

```bash
git clone [https://github.com/zohaib-ahmed-khan/FinSight-Pro-.git](https://github.com/zohaib-ahmed-khan/FinSight-Pro-.git)
cd FinSight-Pro-

```

### Step 2 — Create & Activate a Virtual Environment

```bash
python -m venv venv

# Windows:
venv\Scripts\activate

# macOS / Linux:
source venv/bin/activate

```

### Step 3 — Install Dependencies

```bash
pip install -r requirements.txt

```

### Step 4 — Configure Environment Variables

Create a `.env` file in the root directory (refer to `.env.example`):

```env
GROQ_API_KEY=your_groq_api_key_here

```

### Step 5 — Launch FinSight Pro

```bash
streamlit run playground.py

```

---

## ◈ 08  |  Regulatory & Educational Disclaimer

> **For Educational & Research Purposes Only:** FinSight Pro is an AI-assisted financial research terminal built for informational and analytical demonstration. Market quotes, news feeds, and synthesized outputs may be delayed, incomplete, or inaccurate. Nothing produced by this software constitutes personalized investment, legal, or tax advice. Always verify market figures independently before making financial decisions.

> ## ◈ 09 &nbsp;|&nbsp; Intellectual Property &amp; License

**Copyright © 2026 Zohaib Ahmed Khan — All Rights Reserved.**  
This repository is made visible strictly for portfolio, academic, and technical evaluation purposes. Commercial use, redistribution, white-labeling, or hosted deployment without explicit written authorization from the author is strictly prohibited. See the [`LICENSE`](LICENSE) file for full terms.

---

**Engineered by Zohaib Ahmed Khan**

*Agno Multi-Agent Framework  •  Groq LPU Inference  •  Streamlit  •  Yahoo Finance  •  FPDF2*
