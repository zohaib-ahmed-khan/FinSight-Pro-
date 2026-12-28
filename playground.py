import base64
import glob
import json
import os
import re
import ssl
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st
import yfinance as yf
from dotenv import load_dotenv
from financial_agent import (
    build_financial_agents,
    get_payouts_payload,
    get_psx_ohlcv_df,
    get_ratios_payload,
)

try:
    from fpdf import FPDF
    HAS_FPDF = True
except ImportError:
    HAS_FPDF = False

load_dotenv()
DEFAULT_GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE


def find_brand_logo_path() -> str | None:
    exact_candidates = [
        os.path.join(BASE_DIR, "finsight_logo.jpg"),
        os.path.join(BASE_DIR, "finsight_logo.jpeg"),
        os.path.join(BASE_DIR, "finsight_logo.png"),
        os.path.join(BASE_DIR, "assets", "finsight_logo.jpg"),
        os.path.join(BASE_DIR, "assets", "finsight_logo.jpeg"),
        os.path.join(BASE_DIR, "assets", "finsight_logo.png"),
        os.path.join(BASE_DIR, "Gemini_Generated_Image_debd8ydebd8ydebd.jpeg"),
        os.path.join(BASE_DIR, "Gemini_Generated_Image_debd8ydebd8ydebd.jpg"),
    ]
    for path in exact_candidates:
        if os.path.isfile(path):
            return path

    patterns = [
        os.path.join(BASE_DIR, "*logo*.*"),
        os.path.join(BASE_DIR, "*Gemini*.*"),
        os.path.join(BASE_DIR, "assets", "*.*"),
    ]
    valid_exts = {".jpg", ".jpeg", ".png", ".webp"}
    for pattern in patterns:
        for match in sorted(glob.glob(pattern)):
            if os.path.isfile(match) and os.path.splitext(match)[1].lower() in valid_exts:
                return match
    return None


@st.cache_data(ttl=86400, show_spinner=False)
def get_brand_logo_data_uri(logo_path: str | None) -> str | None:
    if not logo_path or not os.path.isfile(logo_path):
        return None
    try:
        with open(logo_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        ext = os.path.splitext(logo_path)[1].lower()
        if ext == ".png":
            mime = "image/png"
        elif ext == ".webp":
            mime = "image/webp"
        else:
            mime = "image/jpeg"
        return f"data:{mime};base64,{b64}"
    except Exception:
        return None


BRAND_LOGO_PATH = find_brand_logo_path()

st.set_page_config(
    page_title="FinSight Pro | Multi-Agent Financial Research Desk",
    page_icon=BRAND_LOGO_PATH if BRAND_LOGO_PATH else "📊",
    layout="wide",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600;700&display=swap');

    @keyframes spinLaser {
        0% { transform: translate(-50%, -50%) rotate(0deg); }
        100% { transform: translate(-50%, -50%) rotate(360deg); }
    }

    @keyframes pulseBeacon {
        0%, 100% { opacity: 1; transform: scale(1); }
        50% { opacity: 0.4; transform: scale(0.8); }
    }

    @keyframes drawSpark {
        0% { stroke-dashoffset: 180; }
        100% { stroke-dashoffset: 0; }
    }

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }

    .stApp {
        background-color: #030712;
        background-image:
            radial-gradient(rgba(45, 212, 191, 0.14) 1px, transparent 1px),
            radial-gradient(ellipse at 18% 15%, rgba(16, 185, 129, 0.18), transparent 42%),
            radial-gradient(ellipse at 85% 18%, rgba(56, 189, 248, 0.16), transparent 44%),
            radial-gradient(ellipse at 78% 72%, rgba(245, 158, 11, 0.12), transparent 45%),
            linear-gradient(165deg, #030712 0%, #061220 55%, #030813 100%);
        background-size: 24px 24px, 100% 100%, 100% 100%, 100% 100%, 100% 100%;
        color: #e2e8f0;
    }

    .block-container {
        padding-top: 3.1rem !important;
        padding-bottom: 2.4rem !important;
    }

    header[data-testid="stHeader"],
    [data-testid="stHeader"],
    .stAppHeader {
        background: linear-gradient(90deg, rgba(3, 7, 18, 0.92) 0%, rgba(6, 18, 32, 0.90) 55%, rgba(5, 16, 28, 0.92) 100%) !important;
        backdrop-filter: blur(14px) !important;
        border-bottom: 1px solid rgba(45, 212, 191, 0.20) !important;
    }

    header[data-testid="stHeader"] *,
    [data-testid="stHeader"] *,
    .stAppHeader * {
        color: #e2e8f0 !important;
    }

    div[data-testid="stDecoration"] {
        background: linear-gradient(90deg, #10b981, #06b6d4, #f59e0b) !important;
        height: 2px !important;
    }

    .laser-shell {
        position: relative;
        border-radius: 16px;
        padding: 1.5px;
        overflow: hidden;
        margin-bottom: 12px;
        box-shadow: 0 10px 32px rgba(0, 0, 0, 0.55);
    }

    .laser-shell::before {
        content: "";
        position: absolute;
        top: 50%;
        left: 50%;
        width: 220%;
        height: 420%;
        background: conic-gradient(
            from 0deg,
            transparent 0deg,
            rgba(16, 185, 129, 0.95) 45deg,
            rgba(56, 189, 248, 0.95) 95deg,
            transparent 140deg,
            transparent 210deg,
            rgba(245, 158, 11, 0.85) 265deg,
            rgba(45, 212, 191, 0.95) 315deg,
            transparent 360deg
        );
        animation: spinLaser 4.8s linear infinite;
        z-index: 0;
    }

    .laser-shell-emerald::before {
        background: conic-gradient(
            from 0deg,
            transparent 0deg,
            rgba(16, 185, 129, 1) 60deg,
            rgba(45, 212, 191, 0.95) 120deg,
            transparent 175deg,
            rgba(16, 185, 129, 0.25) 360deg
        );
        animation: spinLaser 3.8s linear infinite;
    }

    .laser-shell-amber::before {
        background: conic-gradient(
            from 180deg,
            transparent 0deg,
            rgba(245, 158, 11, 1) 60deg,
            rgba(251, 146, 60, 0.95) 120deg,
            transparent 175deg,
            rgba(245, 158, 11, 0.25) 360deg
        );
        animation: spinLaser 3.8s linear infinite;
    }

    .laser-inner {
        position: relative;
        z-index: 1;
        border-radius: 14.5px;
        background: linear-gradient(135deg, rgba(10, 22, 38, 0.95) 0%, rgba(6, 14, 26, 0.97) 100%);
        backdrop-filter: blur(18px);
    }

    .brand-header-inner {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 16px;
        padding: 15px 20px;
    }

    .brand-left {
        display: flex;
        align-items: center;
        gap: 16px;
    }

    .brand-header-logo {
        width: 56px;
        height: 56px;
        border-radius: 13px;
        object-fit: cover;
        border: 1px solid rgba(251, 191, 36, 0.55);
        box-shadow: 0 0 22px rgba(20, 184, 166, 0.35);
        flex-shrink: 0;
    }

    .brand-header-fallback {
        width: 56px;
        height: 56px;
        border-radius: 13px;
        background: linear-gradient(135deg, #0f766e 0%, #0284c7 100%);
        border: 1px solid rgba(45, 212, 191, 0.55);
        color: #f8fafc;
        font-weight: 800;
        font-size: 16px;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }

    .brand-header-title {
        font-size: 28px;
        font-weight: 800;
        line-height: 1.15;
        color: #f8fafc;
        letter-spacing: -0.4px;
    }

    .brand-header-sub {
        font-size: 13px;
        color: #94a3b8;
        margin-top: 3px;
    }

    .hud-tag {
        font-family: 'JetBrains Mono', monospace;
        font-size: 11px;
        font-weight: 700;
        color: #5eead4;
        background: rgba(13, 148, 136, 0.18);
        border: 1px solid rgba(45, 212, 191, 0.45);
        padding: 6px 12px;
        border-radius: 999px;
        box-shadow: 0 0 16px rgba(20, 184, 166, 0.22);
    }

    .telemetry-strip {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
        padding: 9px 14px;
        border-radius: 12px;
        background: rgba(7, 17, 30, 0.85);
        border: 1px solid rgba(45, 212, 191, 0.24);
        backdrop-filter: blur(12px);
        margin-bottom: 14px;
    }

    .tele-pill {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 11px;
        color: #cbd5e1;
        background: rgba(13, 27, 46, 0.90);
        border: 1px solid rgba(148, 163, 184, 0.22);
        padding: 4px 10px;
        border-radius: 8px;
    }

    .tele-dot {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: #10b981;
        box-shadow: 0 0 10px #10b981;
        animation: pulseBeacon 1.8s infinite;
    }

    .tele-accent {
        color: #5eead4;
        font-weight: 700;
    }

    .tele-warn {
        color: #fbbf24;
        font-weight: 700;
    }

    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, rgba(6, 16, 30, 0.96) 0%, rgba(3, 9, 18, 0.98) 100%) !important;
        border-right: 1px solid rgba(45, 212, 191, 0.28) !important;
        box-shadow: 8px 0 34px rgba(0, 0, 0, 0.6);
    }

    section[data-testid="stSidebar"] .stTextInput input,
    section[data-testid="stSidebar"] .stSelectbox > div > div,
    section[data-testid="stSidebar"] .stTextArea textarea {
        background: rgba(9, 22, 40, 0.85) !important;
        border: 1px solid rgba(45, 212, 191, 0.30) !important;
        border-radius: 10px !important;
        color: #f1f5f9 !important;
    }

    .stTextInput input,
    .stSelectbox > div > div,
    .stTextArea textarea {
        background: rgba(8, 20, 36, 0.82) !important;
        border: 1px solid rgba(56, 189, 248, 0.28) !important;
        border-radius: 11px !important;
        color: #f8fafc !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease;
    }

    .stTextInput input:focus,
    .stSelectbox > div > div:focus-within,
    .stTextArea textarea:focus {
        border-color: #2dd4bf !important;
        box-shadow: 0 0 0 1px rgba(45, 212, 191, 0.45), 0 0 20px rgba(20, 184, 166, 0.25) !important;
    }

    .sidebar-brand {
        display: flex;
        align-items: center;
        gap: 10px;
        padding-bottom: 12px;
        margin-bottom: 10px;
        border-bottom: 1px solid rgba(45, 212, 191, 0.25);
    }

    .sidebar-brand img {
        width: 36px;
        height: 36px;
        border-radius: 9px;
        object-fit: cover;
        border: 1px solid rgba(251, 191, 36, 0.5);
    }

    .sidebar-engine-pill {
        display: inline-block;
        font-family: 'JetBrains Mono', monospace;
        font-size: 10px;
        color: #34d399;
        background: rgba(16, 185, 129, 0.14);
        border: 1px solid rgba(52, 211, 153, 0.35);
        padding: 2px 8px;
        border-radius: 999px;
        margin-top: 2px;
    }

    .filter-box-label {
        font-family: 'JetBrains Mono', monospace;
        font-size: 10.5px;
        font-weight: 700;
        color: #38bdf8;
        letter-spacing: 0.5px;
        text-transform: uppercase;
        margin-top: 6px;
        margin-bottom: 4px;
    }

    button[data-baseweb="tab"] {
        background: rgba(8, 20, 36, 0.78) !important;
        border: 1px solid rgba(148, 163, 184, 0.20) !important;
        border-radius: 11px !important;
        padding: 8px 16px !important;
        margin-right: 8px !important;
        color: #94a3b8 !important;
        font-weight: 600 !important;
        transition: all 0.2s ease !important;
    }

    button[data-baseweb="tab"]:hover {
        border-color: rgba(45, 212, 191, 0.45) !important;
        color: #f8fafc !important;
    }

    button[data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.28) 0%, rgba(6, 182, 212, 0.26) 100%) !important;
        border: 1px solid rgba(45, 212, 191, 0.75) !important;
        color: #ffffff !important;
        box-shadow: 0 0 22px rgba(20, 184, 166, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.14);
    }

    div[data-baseweb="tab-highlight"] {
        background-color: #2dd4bf !important;
        height: 2px !important;
    }

    .section-head-row {
        display: flex;
        align-items: center;
        gap: 12px;
        flex-wrap: wrap;
        margin-bottom: 12px;
        margin-top: 4px;
    }

    .section-head-title {
        font-size: 22px;
        font-weight: 700;
        color: #f8fafc;
        letter-spacing: -0.2px;
    }

    .room-badge {
        font-family: 'JetBrains Mono', monospace;
        font-size: 11px;
        color: #94a3b8;
        background: rgba(15, 28, 46, 0.85);
        border: 1px solid rgba(148, 163, 184, 0.25);
        padding: 4px 11px;
        border-radius: 999px;
    }

    .company-inner {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        padding: 13px 16px;
    }

    .company-inner-emerald {
        background: linear-gradient(125deg, rgba(6, 40, 38, 0.92) 0%, rgba(7, 18, 32, 0.95) 65%, rgba(16, 185, 129, 0.14) 100%);
    }

    .company-inner-amber {
        background: linear-gradient(125deg, rgba(44, 26, 10, 0.92) 0%, rgba(7, 18, 32, 0.95) 65%, rgba(245, 158, 11, 0.14) 100%);
    }

    .company-left {
        display: flex;
        align-items: center;
        gap: 13px;
        min-width: 0;
    }

    .company-card-compact {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        padding: 9px 11px;
        border: 1px solid rgba(45, 212, 191, 0.32);
        border-radius: 12px;
        background: linear-gradient(135deg, rgba(9, 28, 42, 0.88) 0%, rgba(6, 15, 28, 0.92) 100%);
        margin-top: 5px;
        margin-bottom: 10px;
    }

    .company-card-compact-amber {
        border: 1px solid rgba(245, 158, 11, 0.38);
        background: linear-gradient(135deg, rgba(38, 24, 12, 0.88) 0%, rgba(6, 15, 28, 0.92) 100%);
    }

    .company-logo-box {
        width: 40px;
        height: 40px;
        border-radius: 10px;
        background: #ffffff;
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 4px;
        flex-shrink: 0;
        overflow: hidden;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.45);
    }

    .company-logo-box img {
        max-width: 100%;
        max-height: 100%;
        object-fit: contain;
    }

    .company-fallback-badge {
        width: 40px;
        height: 40px;
        border-radius: 10px;
        background: linear-gradient(135deg, #134e4a 0%, #0f172a 100%);
        border: 1px solid rgba(45, 212, 191, 0.45);
        color: #f8fafc;
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 11px;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }

    .company-meta-sub {
        font-family: 'JetBrains Mono', monospace;
        font-size: 10.5px;
        color: #34d399;
        line-height: 1.2;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.4px;
    }

    .company-meta-sub-amber {
        color: #fbbf24;
    }

    .company-meta-title {
        font-weight: 700;
        font-size: 13.5px;
        color: #f8fafc;
        line-height: 1.3;
    }

    .company-tags-row {
        display: flex;
        flex-wrap: wrap;
        gap: 5px;
        margin-top: 4px;
    }

    .mini-tag {
        font-family: 'JetBrains Mono', monospace;
        font-size: 9.5px;
        padding: 1.5px 6px;
        border-radius: 5px;
        background: rgba(15, 23, 42, 0.85);
        border: 1px solid rgba(148, 163, 184, 0.25);
        color: #cbd5e1;
    }

    .mini-tag-low { border-color: rgba(16, 185, 129, 0.5); color: #34d399; }
    .mini-tag-med { border-color: rgba(245, 158, 11, 0.5); color: #fbbf24; }
    .mini-tag-high { border-color: rgba(244, 63, 94, 0.5); color: #fb7185; }

    .spark-wave {
        width: 72px;
        height: 30px;
        flex-shrink: 0;
        opacity: 0.92;
    }

    .spark-wave path {
        stroke-dasharray: 180;
        animation: drawSpark 1.6s ease-out forwards;
    }

    .agent-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 12px;
        margin-top: 14px;
        margin-bottom: 8px;
    }

    @media (max-width: 900px) {
        .agent-grid { grid-template-columns: 1fr; }
    }

    .agent-node {
        background: linear-gradient(145deg, rgba(10, 24, 42, 0.88) 0%, rgba(6, 15, 28, 0.94) 100%);
        border: 1px solid rgba(45, 212, 191, 0.24);
        border-radius: 12px;
        padding: 11px 14px;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
    }

    .agent-node-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        font-size: 12.5px;
        font-weight: 700;
        color: #f1f5f9;
        margin-bottom: 4px;
    }

    .agent-node-sub {
        font-size: 11px;
        color: #94a3b8;
        line-height: 1.35;
    }

    .agent-status {
        font-family: 'JetBrains Mono', monospace;
        font-size: 10px;
        color: #34d399;
    }

    .ratio-row-card {
        background: linear-gradient(145deg, rgba(10, 24, 42, 0.88) 0%, rgba(6, 15, 28, 0.94) 100%);
        border: 1px solid rgba(45, 212, 191, 0.24);
        border-radius: 11px;
        padding: 10px 14px;
        margin-bottom: 4px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 10px;
    }

    .ratio-row-title {
        font-weight: 650;
        font-size: 13.5px;
        color: #f8fafc;
    }

    .ratio-row-val {
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 13.5px;
        color: #34d399;
    }

    .sidebar-stack {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 6px;
        margin-top: 12px;
        padding-top: 10px;
        border-top: 1px solid rgba(45, 212, 191, 0.20);
    }

    .stack-chip {
        background: rgba(9, 22, 40, 0.90);
        border: 1px solid rgba(45, 212, 191, 0.24);
        border-radius: 8px;
        padding: 5px 6px;
        text-align: center;
        font-family: 'JetBrains Mono', monospace;
        font-size: 9.5px;
        color: #cbd5e1;
    }

    .stack-chip span {
        display: block;
        color: #34d399;
        font-weight: 700;
        margin-top: 2px;
    }

    div[data-testid="stMetric"] {
        background: linear-gradient(145deg, rgba(11, 26, 46, 0.88) 0%, rgba(6, 15, 28, 0.94) 100%);
        border: 1px solid rgba(45, 212, 191, 0.30);
        border-radius: 13px;
        padding: 13px 16px;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.38);
    }

    div[data-testid="stMetricValue"] {
        font-family: 'JetBrains Mono', monospace !important;
        font-variant-numeric: tabular-nums !important;
    }

    div[data-testid="stButton"] > button[kind="primary"] {
        background: linear-gradient(90deg, #059669 0%, #0891b2 50%, #0284c7 100%) !important;
        color: #ffffff !important;
        border: 1px solid rgba(94, 234, 212, 0.60) !important;
        border-radius: 12px !important;
        font-weight: 700 !important;
        letter-spacing: 0.25px !important;
        box-shadow: 0 8px 28px rgba(6, 182, 212, 0.36), inset 0 1px 0 rgba(255, 255, 255, 0.25) !important;
        transition: transform 0.16s ease, box-shadow 0.16s ease !important;
    }

    div[data-testid="stButton"] > button[kind="primary"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 34px rgba(16, 185, 129, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.30) !important;
    }

    div[data-testid="stButton"] > button:not([kind="primary"]),
    div[data-testid="stDownloadButton"] > button {
        background: rgba(9, 22, 40, 0.85) !important;
        color: #e2e8f0 !important;
        border: 1px solid rgba(45, 212, 191, 0.35) !important;
        border-radius: 11px !important;
    }

    div[data-testid="stButton"] > button:not([kind="primary"]):hover,
    div[data-testid="stDownloadButton"] > button:hover {
        border-color: #2dd4bf !important;
        color: #ffffff !important;
        box-shadow: 0 4px 18px rgba(20, 184, 166, 0.25) !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# 100-Company Structured Catalog (50 USA + 50 Pakistan PSX)
COMPANY_CATALOG = {
    # ==================== 50 USA EQUITIES ====================
    "NVDA": {"name": "NVIDIA Corporation", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Semiconductors", "risk": "High"},
    "AAPL": {"name": "Apple Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100", "Dow Jones"], "sector": "Consumer Tech", "risk": "Low"},
    "MSFT": {"name": "Microsoft Corporation", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100", "Dow Jones"], "sector": "Cloud & Software", "risk": "Low"},
    "GOOGL": {"name": "Alphabet Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Cloud & Software", "risk": "Medium"},
    "AMZN": {"name": "Amazon.com Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100", "Dow Jones"], "sector": "E-Commerce & Cloud", "risk": "Medium"},
    "META": {"name": "Meta Platforms Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Social & Media", "risk": "High"},
    "TSLA": {"name": "Tesla Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Automotive & EV", "risk": "High"},
    "AMD": {"name": "Advanced Micro Devices", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Semiconductors", "risk": "High"},
    "INTC": {"name": "Intel Corporation", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Semiconductors", "risk": "High"},
    "AVGO": {"name": "Broadcom Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Semiconductors", "risk": "Medium"},
    "QCOM": {"name": "Qualcomm Incorporated", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Semiconductors", "risk": "Medium"},
    "MU": {"name": "Micron Technology Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Semiconductors", "risk": "High"},
    "ARM": {"name": "Arm Holdings plc", "market": "USA", "indexes": ["NASDAQ-100"], "sector": "Semiconductors", "risk": "High"},
    "PLTR": {"name": "Palantir Technologies Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "AI & Cybersecurity", "risk": "High"},
    "SNOW": {"name": "Snowflake Inc.", "market": "USA", "indexes": ["S&P 500"], "sector": "Cloud & Software", "risk": "High"},
    "CRWD": {"name": "CrowdStrike Holdings Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "AI & Cybersecurity", "risk": "High"},
    "PANW": {"name": "Palo Alto Networks Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "AI & Cybersecurity", "risk": "Medium"},
    "NOW": {"name": "ServiceNow Inc.", "market": "USA", "indexes": ["S&P 500"], "sector": "Cloud & Software", "risk": "Medium"},
    "ADBE": {"name": "Adobe Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Cloud & Software", "risk": "Medium"},
    "ORCL": {"name": "Oracle Corporation", "market": "USA", "indexes": ["S&P 500"], "sector": "Cloud & Software", "risk": "Medium"},
    "CRM": {"name": "Salesforce Inc.", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Cloud & Software", "risk": "Medium"},
    "NFLX": {"name": "Netflix Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Social & Media", "risk": "High"},
    "DIS": {"name": "The Walt Disney Company", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Social & Media", "risk": "Medium"},
    "UBER": {"name": "Uber Technologies Inc.", "market": "USA", "indexes": ["S&P 500"], "sector": "E-Commerce & Cloud", "risk": "High"},
    "JPM": {"name": "JPMorgan Chase & Co.", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Banking", "risk": "Low"},
    "BAC": {"name": "Bank of America Corp.", "market": "USA", "indexes": ["S&P 500"], "sector": "Banking", "risk": "Medium"},
    "GS": {"name": "The Goldman Sachs Group", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Banking", "risk": "Medium"},
    "MS": {"name": "Morgan Stanley", "market": "USA", "indexes": ["S&P 500"], "sector": "Banking", "risk": "Medium"},
    "V": {"name": "Visa Inc.", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Payments & FinTech", "risk": "Low"},
    "MA": {"name": "Mastercard Incorporated", "market": "USA", "indexes": ["S&P 500"], "sector": "Payments & FinTech", "risk": "Low"},
    "PYPL": {"name": "PayPal Holdings Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Payments & FinTech", "risk": "High"},
    "COIN": {"name": "Coinbase Global Inc.", "market": "USA", "indexes": ["S&P 500"], "sector": "Payments & FinTech", "risk": "High"},
    "XYZ": {"name": "Block Inc.", "market": "USA", "indexes": ["S&P 500"], "sector": "Payments & FinTech", "risk": "High"},
    "WMT": {"name": "Walmart Inc.", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Consumer & Retail", "risk": "Low"},
    "COST": {"name": "Costco Wholesale Corp.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Consumer & Retail", "risk": "Low"},
    "HD": {"name": "The Home Depot Inc.", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Consumer & Retail", "risk": "Low"},
    "MCD": {"name": "McDonald's Corporation", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Consumer & Retail", "risk": "Low"},
    "KO": {"name": "The Coca-Cola Company", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Consumer & Retail", "risk": "Low"},
    "PEP": {"name": "PepsiCo Inc.", "market": "USA", "indexes": ["S&P 500", "NASDAQ-100"], "sector": "Consumer & Retail", "risk": "Low"},
    "JNJ": {"name": "Johnson & Johnson", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Pharmaceuticals", "risk": "Low"},
    "LLY": {"name": "Eli Lilly and Company", "market": "USA", "indexes": ["S&P 500"], "sector": "Pharmaceuticals", "risk": "Medium"},
    "UNH": {"name": "UnitedHealth Group Inc.", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Healthcare", "risk": "Low"},
    "ABBV": {"name": "AbbVie Inc.", "market": "USA", "indexes": ["S&P 500"], "sector": "Pharmaceuticals", "risk": "Low"},
    "MRK": {"name": "Merck & Co. Inc.", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Pharmaceuticals", "risk": "Low"},
    "PFE": {"name": "Pfizer Inc.", "market": "USA", "indexes": ["S&P 500"], "sector": "Pharmaceuticals", "risk": "Medium"},
    "XOM": {"name": "Exxon Mobil Corporation", "market": "USA", "indexes": ["S&P 500"], "sector": "Energy", "risk": "Medium"},
    "CVX": {"name": "Chevron Corporation", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Energy", "risk": "Low"},
    "CAT": {"name": "Caterpillar Inc.", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Industrials & Aerospace", "risk": "Medium"},
    "GE": {"name": "GE Aerospace", "market": "USA", "indexes": ["S&P 500"], "sector": "Industrials & Aerospace", "risk": "Medium"},
    "BA": {"name": "The Boeing Company", "market": "USA", "indexes": ["S&P 500", "Dow Jones"], "sector": "Industrials & Aerospace", "risk": "High"},

    # ==================== 50 PAKISTAN (PSX) EQUITIES ====================
    "SYS.KA": {"name": "Systems Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "IT & Software", "risk": "Medium"},
    "TRG.KA": {"name": "TRG Pakistan Limited", "market": "PSX", "indexes": ["KSE-100"], "sector": "IT & Software", "risk": "High"},
    "NETSOL.KA": {"name": "NetSol Technologies Ltd.", "market": "PSX", "indexes": ["KSE-100"], "sector": "IT & Software", "risk": "High"},
    "AVN.KA": {"name": "Avanceon Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "IT & Software", "risk": "High"},
    "LUCK.KA": {"name": "Lucky Cement Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Cement", "risk": "Medium"},
    "DGKC.KA": {"name": "D.G. Khan Cement Co.", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Cement", "risk": "High"},
    "MLCF.KA": {"name": "Maple Leaf Cement Factory", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Cement", "risk": "High"},
    "FCCL.KA": {"name": "Fauji Cement Company Ltd.", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Cement", "risk": "Medium"},
    "PIOC.KA": {"name": "Pioneer Cement Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Cement", "risk": "High"},
    "CHCC.KA": {"name": "Cherat Cement Company Ltd.", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Cement", "risk": "Medium"},
    "KOHC.KA": {"name": "Kohat Cement Company Ltd.", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Cement", "risk": "Medium"},
    "MEBL.KA": {"name": "Meezan Bank Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Banking", "risk": "Low"},
    "HBL.KA": {"name": "Habib Bank Limited", "market": "PSX", "indexes": ["KSE-100"], "sector": "Banking", "risk": "Medium"},
    "UBL.KA": {"name": "United Bank Limited", "market": "PSX", "indexes": ["KSE-100"], "sector": "Banking", "risk": "Low"},
    "MCB.KA": {"name": "MCB Bank Limited", "market": "PSX", "indexes": ["KSE-100"], "sector": "Banking", "risk": "Low"},
    "BAFL.KA": {"name": "Bank Alfalah Limited", "market": "PSX", "indexes": ["KSE-100"], "sector": "Banking", "risk": "Medium"},
    "NBP.KA": {"name": "National Bank of Pakistan", "market": "PSX", "indexes": ["KSE-100"], "sector": "Banking", "risk": "Medium"},
    "ABL.KA": {"name": "Allied Bank Limited", "market": "PSX", "indexes": ["KSE-100"], "sector": "Banking", "risk": "Low"},
    "FABL.KA": {"name": "Faysal Bank Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Banking", "risk": "Medium"},
    "AKBL.KA": {"name": "Askari Bank Limited", "market": "PSX", "indexes": ["KSE-100"], "sector": "Banking", "risk": "Medium"},
    "OGDC.KA": {"name": "Oil & Gas Development Co.", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Energy", "risk": "Medium"},
    "PPL.KA": {"name": "Pakistan Petroleum Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Energy", "risk": "Medium"},
    "POL.KA": {"name": "Pakistan Oilfields Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Energy", "risk": "Low"},
    "MARI.KA": {"name": "Mari Energies Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Energy", "risk": "Low"},
    "PSO.KA": {"name": "Pakistan State Oil", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Energy", "risk": "High"},
    "HUBC.KA": {"name": "The Hub Power Company", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Power", "risk": "Medium"},
    "KAPCO.KA": {"name": "Kot Addu Power Company", "market": "PSX", "indexes": ["KSE-100"], "sector": "Power", "risk": "Medium"},
    "FFC.KA": {"name": "Fauji Fertilizer Company", "market": "PSX", "indexes": ["KSE-100"], "sector": "Fertilizer", "risk": "Low"},
    "EFERT.KA": {"name": "Engro Fertilizers Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Fertilizer", "risk": "Low"},
    "ENGRO.KA": {"name": "Engro Corporation Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Conglomerate", "risk": "Low"},
    "EPCL.KA": {"name": "Engro Polymer & Chemicals", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Chemicals", "risk": "High"},
    "LOTCHEM.KA": {"name": "Lotte Chemical Pakistan", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Chemicals", "risk": "Medium"},
    "LCI.KA": {"name": "Lucky Core Industries Ltd.", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Chemicals", "risk": "Low"},
    "ILP.KA": {"name": "Interloop Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Textiles", "risk": "Medium"},
    "NML.KA": {"name": "Nishat Mills Limited", "market": "PSX", "indexes": ["KSE-100"], "sector": "Textiles", "risk": "Medium"},
    "GATM.KA": {"name": "Gul Ahmed Textile Mills", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Textiles", "risk": "High"},
    "MUGHAL.KA": {"name": "Mughal Iron & Steel Ind.", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Steel & Engineering", "risk": "High"},
    "ISL.KA": {"name": "International Steels Ltd.", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Steel & Engineering", "risk": "High"},
    "PAEL.KA": {"name": "Pak Elektron Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Steel & Engineering", "risk": "High"},
    "SEARL.KA": {"name": "The Searle Company Ltd.", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Pharmaceuticals", "risk": "High"},
    "GLAXO.KA": {"name": "GlaxoSmithKline Pakistan", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Pharmaceuticals", "risk": "Medium"},
    "HINOON.KA": {"name": "Highnoon Laboratories Ltd.", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Pharmaceuticals", "risk": "Low"},
    "INDU.KA": {"name": "Indus Motor Company", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Automotive & EV", "risk": "Medium"},
    "HCAR.KA": {"name": "Honda Atlas Cars Pakistan", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Automotive & EV", "risk": "High"},
    "MTL.KA": {"name": "Millat Tractors Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Automotive & EV", "risk": "Low"},
    "PTC.KA": {"name": "Pakistan Telecommunication Co.", "market": "PSX", "indexes": ["KSE-100"], "sector": "Telecom", "risk": "High"},
    "NESTLE.KA": {"name": "Nestle Pakistan Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Consumer & Retail", "risk": "Low"},
    "COLG.KA": {"name": "Colgate-Palmolive Pakistan", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Consumer & Retail", "risk": "Low"},
    "NATF.KA": {"name": "National Foods Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Consumer & Retail", "risk": "Medium"},
    "UNITY.KA": {"name": "Unity Foods Limited", "market": "PSX", "indexes": ["KSE-100", "KMI-30 (Shariah)"], "sector": "Consumer & Retail", "risk": "High"},
}

ALL_COMPANIES = {
    t: f"{meta['name']} ({meta['sector']})" for t, meta in COMPANY_CATALOG.items()
}

COMPANY_DOMAINS = {
    "NVDA": "nvidia.com", "AAPL": "apple.com", "MSFT": "microsoft.com", "GOOGL": "google.com",
    "AMZN": "amazon.com", "META": "meta.com", "TSLA": "tesla.com", "AMD": "amd.com",
    "INTC": "intel.com", "AVGO": "broadcom.com", "QCOM": "qualcomm.com", "MU": "micron.com",
    "ARM": "arm.com", "PLTR": "palantir.com", "SNOW": "snowflake.com", "CRWD": "crowdstrike.com",
    "PANW": "paloaltonetworks.com", "NOW": "servicenow.com", "ADBE": "adobe.com", "ORCL": "oracle.com",
    "CRM": "salesforce.com", "NFLX": "netflix.com", "DIS": "thewaltdisneycompany.com", "UBER": "uber.com",
    "JPM": "jpmorganchase.com", "BAC": "bankofamerica.com", "GS": "goldmansachs.com", "MS": "morganstanley.com",
    "V": "visa.com", "MA": "mastercard.com", "PYPL": "paypal.com", "COIN": "coinbase.com",
    "XYZ": "block.xyz", "WMT": "walmart.com", "COST": "costco.com", "HD": "homedepot.com",
    "MCD": "mcdonalds.com", "KO": "coca-colacompany.com", "PEP": "pepsico.com", "JNJ": "jnj.com",
    "LLY": "lilly.com", "UNH": "unitedhealthgroup.com", "ABBV": "abbvie.com", "MRK": "merck.com",
    "PFE": "pfizer.com", "XOM": "exxonmobil.com", "CVX": "chevron.com", "CAT": "caterpillar.com",
    "GE": "geaerospace.com", "BA": "boeing.com",
    "SYS.KA": "systemsltd.com", "TRG.KA": "trgworld.com", "NETSOL.KA": "netsoltech.com",
    "AVN.KA": "avanceon.ae", "LUCK.KA": "lucky-cement.com", "DGKC.KA": "dgcement.com",
    "MLCF.KA": "kmlg.com", "FCCL.KA": "fccl.com.pk", "PIOC.KA": "pioneercement.com",
    "CHCC.KA": "cheratcement.com", "KOHC.KA": "kohatcement.com", "MEBL.KA": "meezanbank.com",
    "HBL.KA": "hbl.com", "UBL.KA": "ubldigital.com", "MCB.KA": "mcb.com.pk",
    "BAFL.KA": "bankalfalah.com", "NBP.KA": "nbp.com.pk", "ABL.KA": "abl.com",
    "FABL.KA": "faysalbank.com", "AKBL.KA": "askaribank.com", "OGDC.KA": "ogdcl.com",
    "PPL.KA": "ppl.com.pk", "POL.KA": "pakoilfields.com", "MARI.KA": "marienergies.com.pk",
    "PSO.KA": "psopk.com", "HUBC.KA": "hubpower.com", "KAPCO.KA": "kapco.com.pk",
    "FFC.KA": "ffc.com.pk", "EFERT.KA": "engrofertilizers.com", "ENGRO.KA": "engro.com",
    "EPCL.KA": "engropolymer.com", "LOTCHEM.KA": "lottechem.pk", "LCI.KA": "luckycore.com",
    "ILP.KA": "interloop-pk.com", "NML.KA": "nishatmillsltd.com", "GATM.KA": "gulahmed.com",
    "MUGHAL.KA": "mughalsteel.com", "ISL.KA": "isl.com.pk", "PAEL.KA": "pakelektron.com",
    "SEARL.KA": "searlecompany.com", "GLAXO.KA": "pk.gsk.com", "HINOON.KA": "highnoon-labs.com",
    "INDU.KA": "toyota-indus.com", "HCAR.KA": "honda.com.pk", "MTL.KA": "millat.com.pk",
    "PTC.KA": "ptcl.com.pk", "NESTLE.KA": "nestle.pk", "COLG.KA": "colgatepalmolive.com.pk",
    "NATF.KA": "nfoods.com", "UNITY.KA": "unityfoods.pk",
}

RATIO_GUIDES = {
    "eps": {
        "label": "Earnings per Share (EPS)",
        "group": "Per Share & Payout",
        "meaning": "The portion of a company's net profit earned for each individual share.",
        "benchmark": "Steady or growing EPS over time signals strong earning power.",
        "caution": "One-time gains or share buybacks can temporarily boost EPS.",
    },
    "book_value": {
        "label": "Book Value per Share",
        "group": "Per Share & Payout",
        "meaning": "The accounting net asset value (assets minus liabilities) behind each share.",
        "benchmark": "Rising book value per share shows growing balance-sheet equity.",
        "caution": "Software and brand-driven firms often have lower book values because intangible assets are excluded.",
    },
    "payout_ratio": {
        "label": "Cash Payout Ratio (%)",
        "group": "Per Share & Payout",
        "meaning": "The percentage of net profit paid out to shareholders as cash dividends.",
        "benchmark": "Around 30% to 60% is often viewed as balanced, depending on the sector.",
        "caution": "A ratio above 100% means the company is paying out more than it earns, which may not be sustainable.",
    },
    "gross_margin": {
        "label": "Gross Profit Margin (%)",
        "group": "Profitability Margins",
        "meaning": "The percentage of revenue left after subtracting direct production or service costs.",
        "benchmark": "Higher margins reflect stronger pricing power and production efficiency.",
        "caution": "Always compare within the same industry—retailers naturally have lower margins than software firms.",
    },
    "net_margin": {
        "label": "Net Profit Margin (%)",
        "group": "Profitability Margins",
        "meaning": "The percentage of revenue remaining as actual profit after all expenses, interest, and taxes.",
        "benchmark": "Higher and stable net margins indicate strong overall cost control.",
        "caution": "One-off tax credits or non-operating gains can temporarily distort a single period's margin.",
    },
    "pe_ratio": {
        "label": "Price to Earnings (P/E)",
        "group": "Valuation Multiples",
        "meaning": "How much investors are paying for every 1 unit of annual earnings.",
        "benchmark": "Lower P/E can indicate a cheaper valuation, while higher P/E often reflects higher growth expectations.",
        "caution": "A very low P/E can be a value trap if earnings are shrinking or business risk is high.",
    },
    "pb_ratio": {
        "label": "Price to Book (P/B)",
        "group": "Valuation Multiples",
        "meaning": "Compares a stock's market price to its accounting book value per share.",
        "benchmark": "Commonly used to value banks and asset-heavy businesses.",
        "caution": "Less useful on its own for asset-light technology or service companies.",
    },
    "ps_ratio": {
        "label": "Price to Sales (P/S)",
        "group": "Valuation Multiples",
        "meaning": "Compares a company's market value to its annual revenue.",
        "benchmark": "Lower P/S can signal a lower revenue valuation multiple.",
        "caution": "A low P/S is not attractive if the company has weak or negative profit margins.",
    },
    "div_yield": {
        "label": "Dividend Yield (%)",
        "group": "Valuation Multiples",
        "meaning": "The annual cash dividend return expressed as a percentage of the current share price.",
        "benchmark": "Steady yields attract income-focused investors.",
        "caution": "An unusually high yield can happen simply because the share price dropped sharply.",
    },
    "roe": {
        "label": "Return on Equity (ROE %)",
        "group": "Management Efficiency",
        "meaning": "How much profit the company generates from shareholders' equity capital.",
        "benchmark": "15% or higher is generally considered solid when compared with sector peers.",
        "caution": "Heavy borrowing (high debt) can artificially inflate ROE.",
    },
    "roa": {
        "label": "Return on Assets (ROA %)",
        "group": "Management Efficiency",
        "meaning": "How efficiently the company uses its total assets to generate net profit.",
        "benchmark": "Higher ROA shows strong asset productivity.",
        "caution": "Capital-intensive industries like steel, cement, and utilities naturally have lower ROA.",
    },
    "current_ratio": {
        "label": "Current Ratio (Times)",
        "group": "Liquidity & Solvency",
        "meaning": "Measures whether short-term assets are enough to cover short-term liabilities due within one year.",
        "benchmark": "Above 1.0x generally indicates healthy short-term liquidity.",
        "caution": "A very high ratio may sometimes point to slow-moving inventory or idle cash.",
    },
    "debt_to_equity": {
        "label": "Debt to Equity",
        "group": "Liquidity & Solvency",
        "meaning": "Compares total debt to shareholders' equity to show how much the business relies on borrowing.",
        "benchmark": "Lower values generally mean lower debt risk and interest burden.",
        "caution": "Banks and financial institutions naturally operate with higher leverage than industrial firms.",
    },
    "interest_cover": {
        "label": "Interest Cover (Times)",
        "group": "Liquidity & Solvency",
        "meaning": "How many times operating profit can cover the company's interest payments on debt.",
        "benchmark": "Higher coverage indicates comfortable debt-servicing ability.",
        "caution": "Low interest coverage creates pressure if interest rates rise or earnings dip.",
    },
}

PAYOUT_GUIDES = {
    "latest_dps": {
        "label": "Latest Dividend / Payout",
        "meaning": "The most recent cash dividend or corporate payout announced per share.",
        "benchmark": "Consistent or growing payouts signal steady cash generation.",
        "caution": "Special one-time dividends should not be assumed to repeat every year.",
    },
    "div_yield": {
        "label": "Dividend Yield (%)",
        "meaning": "Annual dividend income as a percentage of the current share price.",
        "benchmark": "Best evaluated alongside payout consistency and earnings coverage.",
        "caution": "A sharp drop in share price can make the yield look artificially high.",
    },
    "payout_ratio": {
        "label": "Cash Payout Ratio (%)",
        "meaning": "The share of net earnings distributed to investors as cash dividends.",
        "benchmark": "Moderate payout ratios leave room for both shareholder income and business reinvestment.",
        "caution": "Payouts above 100% of earnings may face cuts if profits slow down.",
    },
    "bonus_right_note": {
        "label": "Bonus Shares & Right Issues",
        "meaning": "Bonus shares give free extra shares from reserves; right issues offer existing shareholders the option to buy new shares.",
        "benchmark": "Bonus issues increase share count while adjusting the share price proportionally.",
        "caution": "Always account for bonus or right adjustments when comparing past share prices or EPS.",
    },
}


def filter_companies(
    market_filter: str,
    index_filter: str = "All Indexes",
    sector_filter: str = "All Sectors",
    risk_filter: str = "All Risk Levels",
    keyword: str = "",
) -> dict:
    clean_risk = risk_filter.split(" ")[0] if risk_filter != "All Risk Levels" else "All"
    q = (keyword or "").strip().lower()
    matched = {}

    for ticker, meta in COMPANY_CATALOG.items():
        if market_filter == "USA (US Stocks)" and meta["market"] != "USA":
            continue
        if market_filter == "Pakistan (PSX)" and meta["market"] != "PSX":
            continue
        if index_filter != "All Indexes" and index_filter not in meta["indexes"]:
            continue
        if sector_filter != "All Sectors" and meta["sector"] != sector_filter:
            continue
        if clean_risk != "All" and meta["risk"] != clean_risk:
            continue
        if q:
            haystack = f"{ticker} {meta['name']} {meta['sector']} {' '.join(meta['indexes'])}".lower()
            if q not in haystack:
                continue
        matched[ticker] = f"{meta['name']} ({meta['sector']} • {meta['risk']} Risk)"

    return matched


def is_psx_ticker(ticker: str) -> bool:
    clean = (ticker or "").strip().upper()
    if clean in COMPANY_CATALOG:
        return COMPANY_CATALOG[clean]["market"] == "PSX"
    return clean.endswith(".KA")


def format_company_label(ticker):
    if ticker == "Custom...":
        return "Custom... (Enter custom ticker)"
    if ticker == "None":
        return "None"
    meta = COMPANY_CATALOG.get(ticker)
    if meta:
        return f"{ticker} — {meta['name']} [{meta['sector']} | {meta['risk']} Risk]"
    return ticker


def _resolve_domain(ticker: str) -> str:
    clean = (ticker or "").strip().upper()
    if clean in COMPANY_DOMAINS:
        return COMPANY_DOMAINS[clean]
    base = clean.replace(".KA", "").lower()
    return f"{base}.com" if base else "example.com"


@st.cache_data(ttl=86400, show_spinner=False)
def get_company_logo_data_uri(ticker: str) -> str | None:
    domain = _resolve_domain(ticker)
    candidate_urls = [
        f"https://www.google.com/s2/favicons?domain={urllib.parse.quote(domain)}&sz=128",
        f"https://icons.duckduckgo.com/ip3/{urllib.parse.quote(domain)}.ico",
    ]
    for url in candidate_urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=5, context=_SSL_CTX) as resp:
                raw = resp.read()
                content_type = (resp.headers.get("Content-Type") or "").lower()
            if not raw or len(raw) < 120:
                continue
            if "png" in content_type or raw[:8] == b"\x89PNG\r\n\x1a\n":
                mime = "image/png"
            elif "jpeg" in content_type or "jpg" in content_type or raw[:2] == b"\xff\xd8":
                mime = "image/jpeg"
            elif "svg" in content_type:
                mime = "image/svg+xml"
            else:
                mime = "image/x-icon"
            b64 = base64.b64encode(raw).decode("ascii")
            return f"data:{mime};base64,{b64}"
        except Exception:
            continue
    return None


def _sparkline_svg(variant: str = "emerald") -> str:
    stroke = "#34d399" if variant == "emerald" else "#fb923c"
    path_d = (
        "M2 24 L15 21 L26 23 L38 14 L50 17 L62 7 L70 4"
        if variant == "emerald"
        else "M2 22 L14 19 L27 21 L39 15 L51 12 L61 14 L70 5"
    )
    return (
        f'<svg class="spark-wave" viewBox="0 0 72 30" fill="none" xmlns="http://www.w3.org/2000/svg">'
        f'<path d="{path_d}" stroke="{stroke}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
        f'</svg>'
    )


def render_company_badge(ticker: str, label: str = "Company", compact: bool = False, variant: str = "emerald"):
    clean = (ticker or "").strip().upper()
    meta = COMPANY_CATALOG.get(clean)
    full_name = meta["name"] if meta else clean
    data_uri = get_company_logo_data_uri(clean)
    spark = _sparkline_svg(variant)

    if meta:
        risk_val = meta["risk"]
        risk_cls = "mini-tag-low" if risk_val == "Low" else ("mini-tag-med" if risk_val == "Medium" else "mini-tag-high")
        idx_str = " / ".join(meta["indexes"])
        tags_html = (
            f'<div class="company-tags-row">'
            f'<span class="mini-tag">{idx_str}</span>'
            f'<span class="mini-tag">{meta["sector"]}</span>'
            f'<span class="mini-tag {risk_cls}">{risk_val} Risk</span>'
            f'</div>'
        )
    else:
        tags_html = ""

    if data_uri:
        icon_html = (
            f'<div class="company-logo-box">'
            f'<img src="{data_uri}" alt="{clean}" />'
            f'</div>'
        )
    else:
        monogram = clean.replace(".KA", "")[:4]
        icon_html = f'<div class="company-fallback-badge">{monogram}</div>'

    sub_cls = "company-meta-sub company-meta-sub-amber" if variant == "amber" else "company-meta-sub"

    if compact:
        compact_cls = "company-card-compact company-card-compact-amber" if variant == "amber" else "company-card-compact"
        st.markdown(
            f"""
            <div class="{compact_cls}">
                <div class="company-left">
                    {icon_html}
                    <div>
                        <div class="{sub_cls}">{label}</div>
                        <div class="company-meta-title">{clean} — {full_name}</div>
                        {tags_html}
                    </div>
                </div>
                {spark}
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        shell_cls = "laser-shell laser-shell-amber" if variant == "amber" else "laser-shell laser-shell-emerald"
        inner_cls = "laser-inner company-inner company-inner-amber" if variant == "amber" else "laser-inner company-inner company-inner-emerald"
        st.markdown(
            f"""
            <div class="{shell_cls}">
                <div class="{inner_cls}">
                    <div class="company-left">
                        {icon_html}
                        <div>
                            <div class="{sub_cls}">{label}</div>
                            <div class="company-meta-title">{clean} — {full_name}</div>
                            {tags_html}
                        </div>
                    </div>
                    {spark}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_result_logos(subject_label: str):
    tickers = []
    if " vs " in subject_label:
        parts = [p.strip() for p in subject_label.split(" vs ")]
        tickers.extend(parts[:2])
    else:
        tickers.append(subject_label.strip())

    known_matches = [t for t in ALL_COMPANIES if re.search(rf"\b{re.escape(t)}\b", subject_label)]
    for t in known_matches:
        if t not in tickers:
            tickers.append(t)

    tickers = [t for t in tickers if t][:2]
    if not tickers:
        return

    cols = st.columns(len(tickers))
    for idx, t in enumerate(tickers):
        with cols[idx]:
            render_company_badge(
                t,
                "Research Report Entity",
                compact=True,
                variant="amber" if idx == 1 else "emerald",
            )


def _render_ratio_item_with_dropdown(key: str, val_str: str):
    meta = RATIO_GUIDES[key]
    st.markdown(
        f"""
        <div class="ratio-row-card">
            <span class="ratio-row-title">{meta['label']}</span>
            <span class="ratio-row-val">{val_str}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander(f"What does {meta['label']} mean?", expanded=False):
        st.markdown(
            f"- **Definition:** {meta['meaning']}\n"
            f"- **Benchmark:** {meta['benchmark']}\n"
            f"- **Caution:** {meta['caution']}"
        )


def _render_ratios_tab(primary_ticker: str, compare_ticker: str | None):
    st.subheader("📐 Financial Ratios")
    p_data = get_ratios_payload(primary_ticker)
    has_compare = bool(compare_ticker and compare_ticker.strip() and compare_ticker.upper() != primary_ticker.upper())
    c_data = get_ratios_payload(compare_ticker) if has_compare else None

    groups = []
    for _, g in RATIO_GUIDES.items():
        if g["group"] not in groups:
            groups.append(g["group"])

    if has_compare and c_data:
        st.caption(f"Side-by-Side Comparison: **{p_data['ticker']}** ({p_data['source_label']}) vs **{c_data['ticker']}** ({c_data['source_label']})")
        for grp in groups:
            st.markdown(f"#### {grp}")
            grp_keys = [k for k, g in RATIO_GUIDES.items() if g["group"] == grp]
            rows = []
            for k in grp_keys:
                meta = RATIO_GUIDES[k]
                rows.append({
                    "Ratio": meta["label"],
                    f"{p_data['ticker']}": p_data.get(k, "N/A"),
                    f"{c_data['ticker']}": c_data.get(k, "N/A"),
                })
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            with st.expander(f"Ratio Definitions & Guide — {grp}", expanded=False):
                for k in grp_keys:
                    meta = RATIO_GUIDES[k]
                    st.markdown(
                        f"**{meta['label']}** — {meta['meaning']}  \n"
                        f"*Benchmark:* {meta['benchmark']} | *Caution:* {meta['caution']}"
                    )
    else:
        st.caption(f"Primary Company: **{p_data['ticker']}** ({p_data['company']}) · Source: **{p_data['source_label']}**")
        for grp in groups:
            st.markdown(f"#### {grp}")
            grp_keys = [k for k, g in RATIO_GUIDES.items() if g["group"] == grp]
            cols = st.columns(2)
            for idx, k in enumerate(grp_keys):
                with cols[idx % 2]:
                    _render_ratio_item_with_dropdown(k, p_data.get(k, "N/A"))


def _render_payouts_tab(primary_ticker: str, compare_ticker: str | None):
    st.subheader("💰 Payouts & Dividends")
    p_pay = get_payouts_payload(primary_ticker)
    p_rat = get_ratios_payload(primary_ticker)
    has_compare = bool(compare_ticker and compare_ticker.strip() and compare_ticker.upper() != primary_ticker.upper())
    c_pay = get_payouts_payload(compare_ticker) if has_compare else None
    c_rat = get_ratios_payload(compare_ticker) if has_compare else None

    if has_compare and c_pay and c_rat:
        st.caption(f"Side-by-Side Payout Comparison: **{p_pay['ticker']}** vs **{c_pay['ticker']}**")
        comp_df = pd.DataFrame([
            {"Metric": "Source", p_pay["ticker"]: p_pay["source_label"], c_pay["ticker"]: c_pay["source_label"]},
            {"Metric": "Latest Dividend / Payout", p_pay["ticker"]: p_pay["latest_dps"], c_pay["ticker"]: c_pay["latest_dps"]},
            {"Metric": "Dividend Yield (%)", p_pay["ticker"]: p_rat.get("div_yield", "N/A"), c_pay["ticker"]: c_rat.get("div_yield", "N/A")},
            {"Metric": "Cash Payout Ratio (%)", p_pay["ticker"]: p_rat.get("payout_ratio", "N/A"), c_pay["ticker"]: c_rat.get("payout_ratio", "N/A")},
            {"Metric": "Latest Date", p_pay["ticker"]: p_pay["last_date"], c_pay["ticker"]: c_pay["last_date"]},
        ])
        st.dataframe(comp_df, use_container_width=True, hide_index=True)

        col_l, col_r = st.columns(2)
        with col_l:
            st.markdown(f"**{p_pay['ticker']} — Payout History**")
            if p_pay["history_rows"]:
                st.dataframe(pd.DataFrame(p_pay["history_rows"]), use_container_width=True, hide_index=True)
            else:
                st.info(f"No live payout rows available for {p_pay['ticker']} (N/A).")
        with col_r:
            st.markdown(f"**{c_pay['ticker']} — Payout History**")
            if c_pay["history_rows"]:
                st.dataframe(pd.DataFrame(c_pay["history_rows"]), use_container_width=True, hide_index=True)
            else:
                st.info(f"No live payout rows available for {c_pay['ticker']} (N/A).")
    else:
        st.caption(f"Primary Company: **{p_pay['ticker']}** ({p_pay['company']}) · Source: **{p_pay['source_label']}**")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Latest Dividend / Payout", p_pay["latest_dps"])
        m2.metric("Dividend Yield", p_rat.get("div_yield", "N/A"))
        m3.metric("Cash Payout Ratio", p_rat.get("payout_ratio", "N/A"))
        m4.metric("Latest Date", p_pay["last_date"])

        st.markdown("#### Payout History")
        if p_pay["history_rows"]:
            st.dataframe(pd.DataFrame(p_pay["history_rows"]), use_container_width=True, hide_index=True)
        else:
            st.info(f"No live payout history rows available right now for {p_pay['ticker']} (N/A).")

    st.markdown("#### Payout Terms & Definitions")
    guide_cols = st.columns(2)
    for idx, (_, g_meta) in enumerate(PAYOUT_GUIDES.items()):
        with guide_cols[idx % 2]:
            with st.expander(f"What is {g_meta['label']}?", expanded=False):
                st.markdown(
                    f"- **Definition:** {g_meta['meaning']}\n"
                    f"- **Benchmark:** {g_meta['benchmark']}\n"
                    f"- **Caution:** {g_meta['caution']}"
                )


def clean_pdf_text(text: str) -> str:
    replacements = {
        "—": "-", "–": "-", "’": "'", "‘": "'", "“": '"', "”": '"',
        "•": "-", "\u202f": " ", "\u00a0": " ", "\u2011": "-", "×": "x",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)

    # Remove escaped dollar signs and LaTeX wrappers like $P/E$
    text = text.replace("\\$", "$")
    text = re.sub(r"\$([^$\n]{1,40})\$", r"\1", text)
    text = re.sub(r"\$\s*\$", "$", text)

    # Strip markdown emphasis/code/blockquote markers
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"__(.*?)__", r"\1", text)
    text = re.sub(r"`(.*?)`", r"\1", text)
    text = re.sub(r"^\s*>\s?", "", text)
    text = re.sub(r"[ \t]+", " ", text).strip()

    return text.encode("latin-1", errors="ignore").decode("latin-1")


def _split_md_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [clean_pdf_text(c.strip()) for c in stripped.split("|")]


def _is_md_separator(line: str) -> bool:
    cleaned = line.replace("|", "").replace(":", "").replace("-", "").replace(" ", "").strip()
    return len(cleaned) == 0 and "-" in line


class ResearchPDF(FPDF):
    def __init__(self, footer_text: str, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.footer_text = footer_text

    def footer(self):
        self.set_y(-16)
        self.set_draw_color(203, 213, 225)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)
        self.set_font("Helvetica", "I", 7.5)
        self.set_text_color(100, 116, 139)
        self.multi_cell(0, 3.8, clean_pdf_text(self.footer_text))
        self.set_xy(self.w - self.r_margin - 25, self.h - 9)
        self.cell(25, 4, f"Page {self.page_no()}", align="R")


def _render_pdf_table(pdf: FPDF, rows: list[list[str]], usable_w: float):
    if not rows:
        return
    col_count = max(len(r) for r in rows)
    norm_rows = [r + [""] * (col_count - len(r)) for r in rows]

    if col_count == 3:
        col_widths = [usable_w * 0.24, usable_w * 0.48, usable_w * 0.28]
    elif col_count == 2:
        col_widths = [usable_w * 0.32, usable_w * 0.68]
    else:
        col_widths = [usable_w / col_count] * col_count

    for r_idx, row in enumerate(norm_rows):
        is_header = r_idx == 0
        pdf.set_font("Helvetica", "B" if is_header else "", 8.5)
        line_h = 4.6

        # Calculate row height from wrapped cells
        cell_lines = []
        max_lines = 1
        for c_idx, val in enumerate(row):
            w = max(col_widths[c_idx] - 4, 10)
            wrapped = pdf.multi_cell(w, line_h, val or "-", dry_run=True, output="LINES")
            wrapped = wrapped or ["-"]
            cell_lines.append(wrapped)
            max_lines = max(max_lines, len(wrapped))

        row_h = max_lines * line_h + 3.2
        if pdf.get_y() + row_h > pdf.h - pdf.b_margin:
            pdf.add_page()

        y_start = pdf.get_y()
        x_curr = pdf.l_margin
        for c_idx, lines in enumerate(cell_lines):
            w = col_widths[c_idx]
            if is_header:
                pdf.set_fill_color(15, 23, 42)
                pdf.set_text_color(255, 255, 255)
            else:
                if r_idx % 2 == 0:
                    pdf.set_fill_color(241, 245, 249)
                else:
                    pdf.set_fill_color(255, 255, 255)
                pdf.set_text_color(30, 41, 59)

            pdf.set_draw_color(203, 213, 225)
            pdf.rect(x_curr, y_start, w, row_h, style="DF")

            pdf.set_xy(x_curr + 2, y_start + 1.6)
            pdf.multi_cell(w - 4, line_h, "\n".join(lines), border=0)
            x_curr += w

        pdf.set_xy(pdf.l_margin, y_start + row_h)

    pdf.ln(3)


def generate_pdf_bytes(result: dict) -> bytes:
    footer_note = (
        "Generated by FinSight Pro (Engineered by Zohaib Ahmed Khan | Agno + Groq + Yahoo Finance + psxdata) "
        "for educational research only. Not personalized investment advice."
    )
    pdf = ResearchPDF(footer_text=footer_note, orientation="P", unit="mm", format="A4")
    pdf.set_margins(14, 14, 14)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    usable_w = pdf.w - pdf.l_margin - pdf.r_margin

    # Header banner
    pdf.set_fill_color(15, 23, 42)
    pdf.rect(pdf.l_margin, 12, usable_w, 25, style="F")

    text_x = pdf.l_margin + 4
    if BRAND_LOGO_PATH and os.path.isfile(BRAND_LOGO_PATH):
        try:
            pdf.image(BRAND_LOGO_PATH, x=pdf.l_margin + 3.5, y=15, w=18.5, h=18.5)
            text_x = pdf.l_margin + 25
        except Exception:
            text_x = pdf.l_margin + 4

    pdf.set_xy(text_x, 15.5)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 13.5)
    pdf.cell(
        usable_w - (text_x - pdf.l_margin) - 4,
        7,
        clean_pdf_text("FinSight Pro - Executive Research Report"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_x(text_x)
    pdf.set_font("Helvetica", "", 8.2)
    meta = f"Subject: {result['ticker']}  |  Mode: {result['mode']}  |  Generated: {result['generated_at']}"
    pdf.cell(usable_w - (text_x - pdf.l_margin) - 4, 6, clean_pdf_text(meta), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(10)
    pdf.set_text_color(30, 41, 59)

    table_buffer: list[list[str]] = []

    def flush_table():
        nonlocal table_buffer
        if table_buffer:
            _render_pdf_table(pdf, table_buffer, usable_w)
            table_buffer = []

    for raw_line in result["answer"].splitlines():
        stripped = raw_line.strip()

        if stripped.startswith("|"):
            if _is_md_separator(stripped):
                continue
            table_buffer.append(_split_md_table_row(stripped))
            continue

        flush_table()

        if not stripped:
            pdf.ln(2.5)
            continue

        line = clean_pdf_text(stripped)
        pdf.set_x(pdf.l_margin)

        if line.startswith("### "):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 10.5)
            pdf.set_text_color(15, 118, 110)
            pdf.multi_cell(usable_w, 5.8, line[4:])
            pdf.set_text_color(30, 41, 59)
        elif line.startswith("## ") or line.startswith("# "):
            pdf.ln(3)
            pdf.set_font("Helvetica", "B", 12)
            pdf.set_text_color(15, 23, 42)
            heading = line.lstrip("#").strip()
            pdf.multi_cell(usable_w, 6.5, heading)
            pdf.set_draw_color(15, 118, 110)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(2)
            pdf.set_text_color(30, 41, 59)
        elif line.startswith("- ") or line.startswith("* "):
            pdf.set_font("Helvetica", "", 9.5)
            pdf.multi_cell(usable_w, 5.2, "  - " + line[2:])
        else:
            pdf.set_font("Helvetica", "", 9.5)
            pdf.multi_cell(usable_w, 5.2, line)

    flush_table()

    output = pdf.output()
    return bytes(output) if isinstance(output, (bytes, bytearray)) else output.encode("latin-1")


@st.cache_data(ttl=900, show_spinner=False)
def load_prices(ticker, period):
    clean = (ticker or "").strip().upper()
    if is_psx_ticker(clean):
        days_map = {"1mo": 32, "3mo": 95, "6mo": 185, "1y": 370}
        days = days_map.get(period, 95)
        start_str = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        psx_df = get_psx_ohlcv_df(clean, start=start_str)
        if psx_df.empty:
            return pd.DataFrame()
        df = psx_df.rename(columns={"close": "Close", "volume": "Volume"})
        cols = ["Close"] + (["Volume"] if "Volume" in df.columns else [])
        df = df[cols].dropna(subset=["Close"]).copy()
        df["MA20"] = df["Close"].rolling(window=20, min_periods=1).mean()
        df["MA50"] = df["Close"].rolling(window=50, min_periods=1).mean()
        return df

    prices = yf.Ticker(clean).history(period=period, interval="1d", auto_adjust=False)
    if prices.empty:
        return pd.DataFrame()
    df = prices[["Close", "Volume"]].dropna(subset=["Close"]).copy()
    df["MA20"] = df["Close"].rolling(window=20, min_periods=1).mean()
    df["MA50"] = df["Close"].rolling(window=50, min_periods=1).mean()
    return df


def resolve_ticker(selected_option, custom_value, default_ticker="NVDA"):
    if selected_option == "Custom...":
        cleaned = (custom_value or "").strip().upper()
        return cleaned if cleaned else default_ticker
    return selected_option.strip().upper()


brand_data_uri = get_brand_logo_data_uri(BRAND_LOGO_PATH)
if brand_data_uri:
    logo_block = f'<img src="{brand_data_uri}" alt="FinSight Pro" class="brand-header-logo" />'
else:
    logo_block = '<div class="brand-header-fallback">FP</div>'

with st.sidebar:
    if brand_data_uri:
        st.markdown(
            f"""
            <div class="sidebar-brand">
                <img src="{brand_data_uri}" alt="FinSight Pro" />
                <div>
                    <div style="font-weight:800;font-size:15px;color:#f8fafc;line-height:1.1;letter-spacing:0.3px;">MISSION CONTROL</div>
                    <div class="sidebar-engine-pill">FinSight Engine • 100 Equities</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.header("Mission Control")

    custom_api_key = st.text_input(
        "Groq API key",
        value="",
        placeholder="Optional (uses configured default key)",
        type="password",
    )
    effective_api_key = custom_api_key.strip() or DEFAULT_GROQ_API_KEY

    model_id = st.selectbox("Model", ["openai/gpt-oss-20b", "openai/gpt-oss-120b"], index=0)

    st.markdown('<div class="filter-box-label">🎯 Equity Screener (100 Stocks)</div>', unsafe_allow_html=True)

    market_filter = st.selectbox("1. Market", ["All Markets (USA + PSX)", "USA (US Stocks)", "Pakistan (PSX)"], index=0)

    if market_filter == "USA (US Stocks)":
        index_options = ["All Indexes", "S&P 500", "NASDAQ-100", "Dow Jones"]
    elif market_filter == "Pakistan (PSX)":
        index_options = ["All Indexes", "KSE-100", "KMI-30 (Shariah)"]
    else:
        index_options = ["All Indexes", "S&P 500", "NASDAQ-100", "Dow Jones", "KSE-100", "KMI-30 (Shariah)"]

    index_filter = st.selectbox("2. Index", index_options, index=0)

    pre_sector_pool = filter_companies(market_filter, index_filter, "All Sectors", "All Risk Levels")
    available_sectors = sorted({COMPANY_CATALOG[t]["sector"] for t in pre_sector_pool})
    sector_filter = st.selectbox("3. Sector", ["All Sectors"] + available_sectors, index=0)

    risk_filter = st.selectbox(
        "4. Risk Profile",
        [
            "All Risk Levels",
            "Low (Defensive / Blue-Chip)",
            "Medium (Balanced Growth)",
            "High (High Volatility / Cyclical)",
        ],
        index=0,
    )

    quick_search = st.text_input(
        "5. Quick search (ticker or name)",
        value="",
        placeholder="e.g. NVDA, Bank, Cement, Interloop...",
    )

    filtered_catalog = filter_companies(market_filter, index_filter, sector_filter, risk_filter, quick_search)
    st.caption(f"Showing **{len(filtered_catalog)}** of **100** companies")

    if not filtered_catalog:
        st.warning("No exact match for these filters. Showing all companies in selected market.")
        filtered_catalog = filter_companies(market_filter)

    primary_options = list(filtered_catalog.keys()) + ["Custom..."]

    primary_choice = st.selectbox(
        "Primary company",
        primary_options,
        index=0,
        format_func=format_company_label,
    )
    default_primary = "SYS.KA" if (market_filter == "Pakistan (PSX)" or index_filter in {"KSE-100", "KMI-30 (Shariah)"}) else "NVDA"
    primary_custom = ""
    if primary_choice == "Custom...":
        primary_custom = st.text_input("Enter primary ticker", value=default_primary)
    ticker = resolve_ticker(primary_choice, primary_custom, default_ticker=default_primary)
    render_company_badge(ticker, "Primary Company", compact=True, variant="emerald")

    market_label = "PSX" if is_psx_ticker(ticker) else "USA"
    same_market_pool = {
        k: v for k, v in filtered_catalog.items()
        if k != ticker and is_psx_ticker(k) == is_psx_ticker(ticker)
    }
    if not same_market_pool:
        same_market_pool = {
            k: v for k, v in ALL_COMPANIES.items()
            if k != ticker and is_psx_ticker(k) == is_psx_ticker(ticker)
        }

    compare_enabled = st.checkbox(f"Compare with another {market_label} company", value=False)
    compare_ticker = None
    if compare_enabled:
        peer_options = list(same_market_pool.keys())
        compare_options = ["None"] + peer_options + ["Custom..."]
        default_peer = peer_options[0] if peer_options else "None"
        default_compare_idx = 1 if peer_options else 0
        compare_choice = st.selectbox(
            f"Second {market_label} company",
            compare_options,
            index=default_compare_idx,
            format_func=format_company_label,
        )
        compare_custom = ""
        if compare_choice == "Custom...":
            custom_hint = "e.g. TRG.KA" if is_psx_ticker(ticker) else "e.g. AMD"
            compare_custom = st.text_input(
                f"Enter second {market_label} ticker ({custom_hint})",
                value=default_peer if default_peer != "None" else "",
            )
        if compare_choice != "None":
            resolved_peer = resolve_ticker(compare_choice, compare_custom, default_ticker=default_peer)
            if is_psx_ticker(ticker) and not resolved_peer.endswith(".KA"):
                resolved_peer = f"{resolved_peer}.KA"
            elif not is_psx_ticker(ticker) and resolved_peer.endswith(".KA"):
                resolved_peer = resolved_peer[:-3]
            if resolved_peer and resolved_peer != ticker:
                compare_ticker = resolved_peer
                render_company_badge(compare_ticker, f"Comparison ({market_label})", compact=True, variant="amber")

    mode = st.radio(
        "Who should answer?",
        ["Team: News + Finance + Risk", "Stock specialist", "News specialist", "Risk & Sentiment specialist"],
        index=0,
    )
    period = st.selectbox("Chart history", ["1mo", "3mo", "6mo", "1y"], index=1)
    if st.button("Clear AI result", use_container_width=True):
        st.session_state.pop("agent_result", None)
        st.rerun()

    st.markdown(
        """
        <div class="sidebar-stack">
            <div class="stack-chip">50 USA + 50 PSX<span>● Live</span></div>
            <div class="stack-chip">Groq LLM<span>● Live</span></div>
            <div class="stack-chip">Agno Team<span>● Live</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

active_subject_badge = f"{ticker} vs {compare_ticker}" if (compare_ticker and compare_ticker != ticker) else ticker
short_risk_label = risk_filter.split(" ")[0] if risk_filter != "All Risk Levels" else "All Risks"

st.markdown(
    f"""
    <div class="laser-shell">
        <div class="laser-inner brand-header-inner">
            <div class="brand-left">
                {logo_block}
                <div>
                    <div class="brand-header-title">FinSight Pro</div>
                    <div class="brand-header-sub">
                        Multi-Agent Financial Research Desk (50 USA + 50 Pakistan PSX) &nbsp;|&nbsp; Engineered by Zohaib Ahmed Khan
                    </div>
                </div>
            </div>
            <div class="hud-tag">EQUITY INTELLIGENCE DESK</div>
        </div>
    </div>
    <div class="telemetry-strip">
        <span class="tele-pill"><span class="tele-dot"></span> DESK: <span class="tele-accent">ONLINE</span></span>
        <span class="tele-pill">INDEX: <span class="tele-accent">{index_filter}</span></span>
        <span class="tele-pill">SECTOR: <span class="tele-accent">{sector_filter}</span></span>
        <span class="tele-pill">RISK: <span class="tele-warn">{short_risk_label}</span></span>
        <span class="tele-pill">SUBJECT: <span class="tele-accent">{active_subject_badge}</span></span>
    </div>
    """,
    unsafe_allow_html=True,
)

quick_prompts = {
    "Company overview": "Explain the company's business, latest available stock metrics, and risk context in simple words.",
    "Head-to-head comparison": "Compare the selected companies across price/fundamentals, recent news, and key risks in a clear table.",
    "Sector & risk evaluation": "Evaluate how this company stacks up in its sector and whether its fundamentals fit the selected risk profile.",
    "News & sentiment": "Find recent relevant news, sentiment tone, and implications with dates and sources.",
}

report_tab, chart_tab, ratios_tab, payouts_tab, evidence_tab, learn_tab = st.tabs([
    "🧠 Ask the Agents",
    "📊 Market Chart",
    "📐 Financial Ratios",
    "💰 Payouts & Dividends",
    "🔍 Actual Agent Activity",
    "🎓 How the System Works",
])

with report_tab:
    st.markdown(
        """
        <div class="section-head-row">
            <div class="section-head-title">Ask a financial research question</div>
            <span class="room-badge">Multi-Agent Research Room</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if compare_ticker and compare_ticker != ticker:
        b_col1, b_col2 = st.columns(2)
        with b_col1:
            render_company_badge(ticker, "Primary Company", variant="emerald")
        with b_col2:
            render_company_badge(compare_ticker, "Comparison Company", variant="amber")
    else:
        render_company_badge(ticker, "Selected Company", variant="emerald")

    mission = st.selectbox("Quick question", list(quick_prompts), index=0)
    custom = st.text_area("Or write your own question", placeholder="Compare SYS.KA vs ILP.KA or NVDA vs AVGO...", height=95)
    query = custom.strip() or quick_prompts[mission]

    primary_meta = COMPANY_CATALOG.get(ticker, {})
    primary_name = primary_meta.get("name", ticker)
    if compare_ticker:
        compare_meta = COMPANY_CATALOG.get(compare_ticker, {})
        compare_name = compare_meta.get("name", compare_ticker)
        target_label = f"{ticker} vs {compare_ticker}"
        subject_text = (
            f"Primary company: {ticker} ({primary_name}) | Comparison company: {compare_ticker} ({compare_name}) | "
            f"Active Filters -> Index: {index_filter}, Sector: {sector_filter}, Risk Profile: {risk_filter}"
        )
    else:
        target_label = ticker
        subject_text = (
            f"Company: {ticker} ({primary_name}) | "
            f"Active Filters -> Index: {index_filter}, Sector: {sector_filter}, Risk Profile: {risk_filter}"
        )

    st.caption(
        f"Subject: {target_label} | Index: {index_filter} | Sector: {sector_filter} | Risk: {short_risk_label} | Mode: {mode}"
    )

    if st.button("🚀 Run Financial Research", type="primary", use_container_width=True):
        if not effective_api_key:
            st.error("No Groq API key configured. Add GROQ_API_KEY to .env or enter one in the sidebar.")
        else:
            try:
                os.environ["GROQ_API_KEY"] = effective_api_key
                news_agent, stock_agent, risk_agent, finance_team = build_financial_agents(model_id)
                if mode.startswith("Team"):
                    selected = finance_team
                elif mode == "Stock specialist":
                    selected = stock_agent
                elif mode == "News specialist":
                    selected = news_agent
                else:
                    selected = risk_agent

                prompt = f"{subject_text}. Research question: {query}"
                with st.spinner("Running specialist agents, tools, and team synthesis..."):
                    response = selected.run(prompt)

                member_runs = list(getattr(response, "member_responses", None) or [])
                if not member_runs:
                    member_runs = [response]

                activity = []
                for run in member_runs:
                    tools = []
                    for tool in (getattr(run, "tools", None) or []):
                        tools.append({
                            "tool": str(getattr(tool, "tool_name", "Unknown tool")),
                            "arguments": str(getattr(tool, "tool_args", ""))[:1200],
                            "result_preview": str(getattr(tool, "result", ""))[:3500],
                        })
                    activity.append({
                        "agent": getattr(run, "agent_name", None) or mode,
                        "answer": str(getattr(run, "content", "") or ""),
                        "tools": tools,
                    })

                st.session_state.agent_result = {
                    "ticker": target_label,
                    "mode": mode,
                    "model": model_id,
                    "answer": str(getattr(response, "content", "") or "No answer was returned."),
                    "activity": activity,
                    "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                }
            except Exception as error:
                st.error(f"Agent run failed: {error}")
                st.info("Check your Groq key/model, network, quota, and external finance/news tool availability.")

    st.markdown(
        f"""
        <div class="agent-grid">
            <div class="agent-node">
                <div class="agent-node-head">
                    <span>📊 Stock Data Agent</span>
                    <span class="agent-status">● Ready</span>
                </div>
                <div class="agent-node-sub">Fetches real-time valuation, ratios, and price fundamentals for {active_subject_badge}.</div>
            </div>
            <div class="agent-node">
                <div class="agent-node-head">
                    <span>📰 News & Catalyst Agent</span>
                    <span class="agent-status">● Ready</span>
                </div>
                <div class="agent-node-sub">Scans market headlines, corporate filings, and sector catalysts with timestamps.</div>
            </div>
            <div class="agent-node">
                <div class="agent-node-head">
                    <span>🛡️ Risk & Sentiment Agent</span>
                    <span class="agent-status">● Ready</span>
                </div>
                <div class="agent-node-sub">Evaluates volatility exposure, {short_risk_label} alignment, and downside risks.</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    result = st.session_state.get("agent_result")
    if result:
        st.divider()
        render_result_logos(result["ticker"])
        st.caption(f"Last successful run: {result['generated_at']} | {result['ticker']} | {result['mode']}")
        st.markdown(result["answer"])

        safe_name = result["ticker"].replace(" ", "_").replace("/", "-")
        dl_col1, dl_col2 = st.columns(2)
        with dl_col1:
            if HAS_FPDF:
                try:
                    pdf_bytes = generate_pdf_bytes(result)
                    st.download_button(
                        "📄 Download Research Report (.pdf)",
                        data=pdf_bytes,
                        file_name=f"FinSight_Pro_{safe_name}_report.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                    )
                except Exception as pdf_err:
                    st.warning(f"PDF export unavailable: {pdf_err}")
            else:
                st.info("Install `fpdf2` (`python -m pip install fpdf2`) to enable PDF export.")

        with dl_col2:
            st.download_button(
                "📝 Download Research Note (.md)",
                data=result["answer"],
                file_name=f"FinSight_Pro_{safe_name}_note.md",
                mime="text/markdown",
                use_container_width=True,
            )

        st.warning("Educational demonstration only. Verify market data and original sources before making any investment decision.")

with chart_tab:
    primary_title = ALL_COMPANIES.get(ticker, ticker)
    is_compare_mode = bool(compare_ticker and compare_ticker != ticker)
    curr_unit = "PKR" if is_psx_ticker(ticker) else "USD"
    src_note = (
        "psxdata (PSX Market Data — unadjusted historical bars)"
        if is_psx_ticker(ticker)
        else "Yahoo Finance US Market Data"
    )

    if is_compare_mode:
        b_col1, b_col2 = st.columns(2)
        with b_col1:
            render_company_badge(ticker, "Primary Company", variant="emerald")
        with b_col2:
            render_company_badge(compare_ticker, "Comparison Company", variant="amber")
        compare_title = ALL_COMPANIES.get(compare_ticker, compare_ticker)
        st.subheader(f"Comparison Chart: {ticker} ({primary_title}) vs {compare_ticker} ({compare_title}) — {period}")
        st.caption(f"Normalized % performance chart ({src_note}).")
    else:
        render_company_badge(ticker, "Selected Company", variant="emerald")
        st.subheader(f"{ticker} — {primary_title} ({period})")
        st.caption(f"This chart pulls historical prices directly from {src_note} via Python. It is not generated by the LLM.")
        col_ma1, col_ma2 = st.columns(2)
        show_ma20 = col_ma1.checkbox("Show MA20", value=True)
        show_ma50 = col_ma2.checkbox("Show MA50", value=True)

    chart_key = (ticker, compare_ticker if is_compare_mode else None, period)
    if st.button("Load / Refresh Price History", use_container_width=True):
        load_prices.clear()
        st.session_state.chart_selection = chart_key

    if st.session_state.get("chart_selection") != chart_key:
        st.info("Click Load / Refresh Price History to request actual market data.")
    else:
        try:
            with st.spinner("Reading available historical prices..."):
                prices_a = load_prices(ticker, period)
                prices_b = load_prices(compare_ticker, period) if is_compare_mode else pd.DataFrame()

            if prices_a.empty:
                st.warning(f"No historical prices were returned for {ticker} ({primary_title}) in period {period}.")
            elif is_compare_mode and prices_b.empty:
                st.warning(f"No historical prices were returned for {compare_ticker} ({ALL_COMPANIES.get(compare_ticker, compare_ticker)}) in period {period}.")
            elif not is_compare_mode:
                first = float(prices_a["Close"].iloc[0])
                last = float(prices_a["Close"].iloc[-1])
                period_change = (last / first - 1) * 100 if first else 0.0

                left, middle, right = st.columns(3)
                left.metric(f"{ticker} Latest Close", f"{curr_unit} {last:,.2f}")
                middle.metric(f"{ticker} Window Change", f"{period_change:+.2f}%")
                right.metric("Last Bar Date", prices_a.index[-1].strftime("%Y-%m-%d"))

                plot_cols = ["Close"]
                if show_ma20:
                    plot_cols.append("MA20")
                if show_ma50:
                    plot_cols.append("MA50")
                st.line_chart(prices_a[plot_cols], height=340)

                with st.expander(f"Show last 12 historical rows — {ticker} ({primary_title})"):
                    st.dataframe(prices_a.tail(12), use_container_width=True)
                st.caption("Daily bar may be provisional during a trading session. Verify before using them.")
            else:
                compare_title = ALL_COMPANIES.get(compare_ticker, compare_ticker)
                first_a, last_a = float(prices_a["Close"].iloc[0]), float(prices_a["Close"].iloc[-1])
                first_b, last_b = float(prices_b["Close"].iloc[0]), float(prices_b["Close"].iloc[-1])
                chg_a = (last_a / first_a - 1) * 100 if first_a else 0.0
                chg_b = (last_b / first_b - 1) * 100 if first_b else 0.0

                c1, c2, c3, c4 = st.columns(4)
                c1.metric(f"{ticker} Close", f"{curr_unit} {last_a:,.2f}", f"{chg_a:+.2f}%")
                c2.metric(f"{compare_ticker} Close", f"{curr_unit} {last_b:,.2f}", f"{chg_b:+.2f}%")
                spread = chg_a - chg_b
                leader = ticker if spread >= 0 else compare_ticker
                c3.metric("Period Leader", leader, f"{abs(spread):.2f}% ahead")
                c4.metric("Last Bar Date", prices_a.index[-1].strftime("%Y-%m-%d"))

                norm_a = ((prices_a["Close"] / first_a) - 1.0) * 100.0
                norm_b = ((prices_b["Close"] / first_b) - 1.0) * 100.0
                comp_df = pd.DataFrame({
                    f"{ticker} ({primary_title}) %": norm_a,
                    f"{compare_ticker} ({compare_title}) %": norm_b,
                }).dropna()

                st.markdown(f"**Relative Return Comparison (%) — {ticker} vs {compare_ticker}**")
                st.line_chart(comp_df, height=340)

                with st.expander(f"Show side-by-side recent closing prices ({ticker} vs {compare_ticker})"):
                    raw_comp = pd.DataFrame({
                        f"{ticker} Close ({curr_unit})": prices_a["Close"],
                        f"{compare_ticker} Close ({curr_unit})": prices_b["Close"],
                    }).dropna()
                    st.dataframe(raw_comp.tail(12), use_container_width=True)
                st.caption("Educational visual comparison only. Verify market data before making any investment decision.")
        except Exception as error:
            st.warning(f"Market data source was unavailable: {error}")

with ratios_tab:
    _render_ratios_tab(ticker, compare_ticker)

with payouts_tab:
    _render_payouts_tab(ticker, compare_ticker)

with evidence_tab:
    st.subheader("Actual tool usage and member outputs")
    result = st.session_state.get("agent_result")
    if not result:
        st.info("Run a research question first. Only actual returned agent outputs are displayed here.")
    else:
        for index, item in enumerate(result["activity"], start=1):
            with st.expander(f"{index}. {item['agent']} | {len(item['tools'])} reported tool calls", expanded=True):
                st.markdown(item["answer"] or "No separate member summary was available in this response.")
                for tool_number, tool in enumerate(item["tools"], start=1):
                    st.write("Tool:", tool["tool"])
                    st.code(tool["arguments"], language="text")
                    st.text_area(
                        "Returned observation (truncated)",
                        tool["result_preview"],
                        height=125,
                        key=f"tool_{index}_{tool_number}",
                    )
        st.caption("If no tool calls are listed, no tool-call evidence was exposed by this run.")

with learn_tab:
    st.subheader("How the four-role research desk works")
    st.code(
        "FILTERS (MARKET -> INDEX -> SECTOR -> RISK -> SEARCH)\n"
        "                         |\n"
        "                         v\n"
        "        AGNO TEAM COORDINATOR (GROQ LLM)\n"
        "          |              |              |\n"
        "          v              v              v\n"
        "     NEWS AGENT     STOCK AGENT    RISK AGENT\n"
        "     (US/PK RSS)    (Yahoo/PSX)  (Range & Risk)\n"
        "                         |\n"
        "                         v\n"
        "            SYNTHESIZED RESEARCH BRIEF",
        language="text",
    )
    st.markdown("**Smart Screener Filters:** Filter across **100 equities** (50 USA + 50 PSX) by **Index** (`S&P 500`, `NASDAQ-100`, `Dow Jones`, `KSE-100`, `KMI-30`), **Sector**, **Risk Profile** (`Low`, `Medium`, `High`), and **Keyword**.")
    st.warning("No actual orders, trades, or portfolio transactions are performed by this application.")

st.divider()
st.caption("FinSight Pro | Engineered by Zohaib Ahmed Khan | Agno + Groq + Yahoo Finance + psxdata | Educational research only")
