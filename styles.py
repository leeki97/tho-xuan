# -*- coding: utf-8 -*-
"""CSS giao diện hệ thống."""

from __future__ import annotations

import streamlit as st

APP_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif !important;
}

.main { background-color: #f8fafc; }

.hero-card {
    background: linear-gradient(135deg, rgba(15, 23, 42, 0.94) 0%, rgba(30, 58, 138, 0.90) 100%);
    color: #f8fafc;
    border-radius: 14px;
    padding: 26px 30px;
    margin-bottom: 12px;
    box-shadow: 0 10px 25px rgba(15, 23, 42, 0.16);
}

.hero-badge {
    display: inline-block;
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.24);
    color: #7dd3fc;
    font-size: 12px;
    font-weight: 600;
    padding: 4px 12px;
    border-radius: 999px;
    margin-bottom: 12px;
}

.hero-heading {
    font-size: 28px;
    font-weight: 700;
    line-height: 1.25;
    margin-bottom: 12px;
    color: #ffffff;
}

.hero-subtext {
    font-size: 14.5px;
    line-height: 1.65;
    color: #e2e8f0;
    margin: 0 0 16px 0;
}

.hero-prompt {
    font-size: 15px;
    font-weight: 600;
    color: #7dd3fc;
}

.summary-box {
    background-color: #ffffff;
    border-left: 5px solid #1e3a8a;
    padding: 16px 20px;
    border-radius: 6px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
    margin-bottom: 16px;
    font-size: 14.5px;
    line-height: 1.65;
    color: #1e293b;
}

.legend-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 10px;
    font-size: 12.5px;
    color: #334155;
}

.legend-pill {
    padding: 3px 9px;
    border-radius: 999px;
    border: 1px solid #cbd5e1;
    background: #ffffff;
}

.rp5-container {
    width: 100%;
    max-height: 620px;
    overflow: auto;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    background: #ffffff;
    box-shadow: 0 2px 6px rgba(0,0,0,0.06);
    cursor: grab;
}

.rp5-table {
    border-collapse: separate;
    border-spacing: 0;
    width: max-content;
    font-family: 'Inter', sans-serif;
    font-size: 13px;
    text-align: center;
}

.rp5-table th, .rp5-table td {
    border-right: 1px solid #e2e8f0;
    border-bottom: 1px solid #e2e8f0;
    padding: 6px 10px;
    white-space: nowrap;
}

.day-start-col {
    border-left: 2.5px solid #475569 !important;
}

.sticky-col {
    position: sticky;
    left: 0;
    background-color: #f1f5f9 !important;
    z-index: 3;
    text-align: left !important;
    font-weight: 600;
    color: #1e293b;
    border-right: 2px solid #94a3b8 !important;
}

.sticky-top-day {
    position: sticky;
    top: 0;
    z-index: 4;
    height: 34px;
    box-sizing: border-box;
}

.sticky-col.sticky-top-day {
    z-index: 6 !important;
}

.sticky-top-hour {
    position: sticky;
    top: 34px;
    z-index: 4;
    border-bottom: 2px solid #94a3b8 !important;
}

.sticky-col.sticky-top-hour {
    z-index: 6 !important;
}

.day-header {
    background-color: #1e3a8a;
    color: white;
    font-size: 13px;
    padding: 7px 8px;
}

.hour-cell {
    background-color: #f8fafc;
    font-weight: bold;
    color: #334155;
}

.stButton>button {
    border-radius: 6px;
    font-weight: 600;
}
.sb-help,.sb-list {display:none}
.sb-wide-help,.sb-help {font-size:13px;opacity:.8}
@media (max-width: 760px) {
  .sb-wide-help,div.rp5-container {display:none!important}
  .sb-help,.sb-list {display:block}
  .block-container {padding:3.6rem 12px 2rem!important;max-width:100%!important}
  [data-testid="stVerticalBlock"] {gap:.55rem}
  [data-testid="stHorizontalBlock"] {gap:.5rem}
  .st-key-sb_units [data-testid="stHorizontalBlock"],.st-key-sb_summary [data-testid="stHorizontalBlock"],.st-key-sb_filter [data-testid="stHorizontalBlock"] {display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
  .st-key-sb_units [data-testid="stHorizontalBlock"] {grid-template-columns:1.36fr .86fr 1fr}
  .st-key-sb_filter [data-testid="stColumn"]:first-child {grid-column:1/-1}
  :is(.st-key-sb_summary,.st-key-sb_units,.st-key-sb_filter) [data-testid="stColumn"] {width:100%!important;min-width:0!important;max-width:100%!important}
  .st-key-sb_heading [data-testid="stHorizontalBlock"] {display:block}
  .st-key-sb_heading [data-testid="stColumn"] {width:100%!important;margin-bottom:6px}
  div[data-testid="stMetric"] {padding:9px 10px;background:#f2f7fb;border:1px solid #dae6f1;border-radius:12px;color:#133451;min-height:94px}
  [data-testid="stMetricValue"] {font-size:clamp(17px,5.25vw,24px)!important;font-weight:650}
  [data-testid="stMetricLabel"] p,[data-testid="stMetricDelta"] {font-size:12px!important;color:#405977!important}
  [data-testid="stMetricDelta"] svg {display:none}
  [data-testid="stMetricValue"] div,[data-testid="stMetricDelta"] div {white-space:normal!important;line-height:1.35}
  .stButton button, [data-baseweb="select"]>div {min-height:44px}
  .st-key-sb_units [data-baseweb="select"]>div {padding-inline:5px;font-size:13px}
  h1 {font-size:23px!important;padding:0!important}
  h3 {font-size:19px!important;padding:.25em 0!important}
  .hero-card {padding:21px 18px;margin:0}
  .hero-heading {font-size:24px}
  .summary-box {padding:10px;font-size:14px;margin:0}
  .sb-list {font:14px/1.35 system-ui,sans-serif;color:#123450;font-variant-numeric:tabular-nums}
  .sb-list details.sb-day {margin:0 0 12px;border:1px solid #d4e2ef;border-radius:13px;background:#fff}
  .sb-labels {position:sticky;top:calc(3.75rem + 44px);z-index:3;background:#edf4fa;border-radius:12px 12px 0 0;box-shadow:0 1px #d4e2ef}
  .sb-list summary.sb-date {position:sticky;top:3.75rem;z-index:4;display:flex;align-items:center;justify-content:space-between;height:44px;background:#133859;color:white;font-weight:650;font-size:14px;padding:9px 12px;border-radius:12px 12px 0 0}
  .sb-list .sb-grid {display:grid;grid-template-columns:1fr 1.25fr 1.3fr .94fr .91fr 15px;align-items:center;text-align:center;padding:0 6px;min-height:48px}
  .sb-list .sb-labels {font-weight:600;font-size:clamp(10px,3vw,13px);min-height:44px}
  .sb-labels small {display:block;font-size:11px;font-weight:400;color:#496380}
  .sb-list details {border-bottom:1px solid #e4ebf1}
  .sb-list summary {cursor:pointer;list-style:none;touch-action:manipulation;font-size:clamp(12px,3.65vw,16px)}
  .sb-list summary::-webkit-details-marker {display:none}
  .sb-list summary::after {content:"+";font-size:18px;color:#39718b}
  .sb-list details[open]>summary::after {content:"−"}
  .sb-list summary.sb-date::after {content:"Mở ngày ＋";font-weight:450;color:#d1e9fc;font-size:12px}
  .sb-list details[open]>summary.sb-date::after {content:"Thu gọn −"}
  .sb-list details.sb-day:not([open]) summary.sb-date {border-radius:12px}
  .sb-list .now summary {background:#dcf6f3;box-shadow:inset 3px 0 #117a78}
  .sb-list .past summary {color:#687889;background:#f8fafc}
  .sb-list summary b {display:inline-block;padding:4px;border-radius:6px;color:#133451}
  .sb-list dl {margin:0;padding:6px 12px 12px;background:#f1f6fa;font-size:13px}
  .sb-list dl>div {padding:6px 0;display:flex;justify-content:space-between;gap:10px;border-bottom:1px solid #dbe7ef}
  .sb-list dt {font-weight:450;color:#456076}
  .sb-list dd {margin:0;text-align:right;max-width:56%;overflow-wrap:anywhere;font-weight:600}
  .sb-list dd div {display:inline-block;margin-left:5px}
  .sb-list .rp5-unit {color:#536b80;font-weight:400}
}
@media (max-width:359px) {
 .st-key-sb_units [data-testid="stHorizontalBlock"] {grid-template-columns:repeat(2,minmax(0,1fr))}
 .st-key-sb_units [data-testid="stColumn"]:first-child {grid-column:1/-1}
}
.sb-stat {margin-bottom:12px;display:flex;flex-wrap:wrap;align-items:baseline;gap:5px 10px;font-size:13px;padding:9px 12px;background:#f0f6fa;color:#425c75;border-radius:10px;font-variant-numeric:tabular-nums}
.sb-stat strong {font-size:20px;color:#103857;letter-spacing:-.5px}
.sb-stat span:last-child {margin-left:auto}
.sb-lines {margin:5px 0 10px;display:flex;gap:18px;font-size:13px}
.sb-lines span:before {content:"";display:inline-block;vertical-align:middle;width:20px;margin-right:6px;border-top:3px solid #dc592b}
.sb-lines span+span:before {border-top:3px dashed #3473cb}
</style>
"""


def inject_app_styles() -> None:
    st.markdown(APP_CSS, unsafe_allow_html=True)

