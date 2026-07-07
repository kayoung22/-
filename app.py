"""Daily Finance Insight — Streamlit 버전.

네이버 금융 시가총액 상위 종목을 실시간으로 스크래핑하고, LangChain + OpenAI로
시장 요약을 생성한다. 화면 디자인은 index.html의 화이트 테마 대시보드와
동일한 색상/카드 스타일을 그대로 재사용한다.
"""

import os
from datetime import datetime
from html import escape

import requests
import streamlit as st
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

load_dotenv()

st.set_page_config(page_title="Daily Finance Insight", page_icon="◆", layout="wide")

WEEKDAY_KO = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]

# index.html / style.css와 동일한 화이트 테마 색상 토큰을 그대로 재사용한다.
CUSTOM_CSS = """
<style>
:root {
  --page-bg: #f4f5f8;
  --surface-1: #ffffff;
  --surface-2: #f3f4f7;
  --surface-hover: #eceef3;
  --border-hairline: rgba(15, 23, 42, 0.08);
  --border-hairline-strong: rgba(15, 23, 42, 0.16);
  --text-primary: #10182b;
  --text-secondary: #4b5568;
  --text-muted: #8892a4;
  --brand-accent: #4a3aa7;
  --brand-accent-soft: rgba(74, 58, 167, 0.10);
  --up: #e34948;
  --up-bg: rgba(227, 73, 72, 0.10);
  --down: #2a78d6;
  --down-bg: rgba(42, 120, 214, 0.10);
  --status-error: #d1550f;
  --radius-card: 14px;
  --shadow-card: 0 1px 2px rgba(15, 23, 42, 0.05), 0 8px 24px rgba(15, 23, 42, 0.08);
  --font-sans: system-ui, -apple-system, "Segoe UI", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif;
}

html, body, [class*="css"] { font-family: var(--font-sans); }
.stApp { background: var(--page-bg); }
#MainMenu, footer, header[data-testid="stHeader"] { display: none; }
.block-container { max-width: 1100px; padding-top: 2.5rem; padding-bottom: 3rem; }

.app-header {
  display: flex; align-items: center; justify-content: space-between;
  flex-wrap: wrap; gap: 12px; padding-bottom: 20px; margin-bottom: 8px;
  border-bottom: 1px solid var(--border-hairline);
}
.app-header .brand { display: flex; align-items: center; gap: 10px; }
.app-header .brand-mark { color: var(--brand-accent); font-size: 20px; line-height: 1; }
.app-header h1 { font-size: 22px; font-weight: 700; letter-spacing: -0.02em; color: var(--text-primary); margin: 0; }
.app-header .header-date { color: var(--text-secondary); font-size: 14px; font-variant-numeric: tabular-nums; }

.section-head { display: flex; align-items: baseline; gap: 10px; margin: 24px 0 14px; }
.section-head h2 { font-size: 17px; font-weight: 700; color: var(--text-primary); margin: 0; letter-spacing: -0.01em; }
.section-sub { color: var(--text-muted); font-size: 13px; }

.table-card {
  background: var(--surface-1); border: 1px solid var(--border-hairline);
  border-radius: var(--radius-card); box-shadow: var(--shadow-card); overflow: hidden;
}
.table-card table { width: 100%; border-collapse: collapse; }
.table-card thead th {
  text-align: left; font-size: 12px; font-weight: 600; color: var(--text-muted);
  text-transform: uppercase; letter-spacing: 0.02em; background: var(--surface-2);
  padding: 12px 16px; border-bottom: 1px solid var(--border-hairline);
}
.table-card thead th.col-num, .table-card tbody td.col-num { text-align: right; }
.table-card tbody td {
  padding: 12px 16px; border-bottom: 1px solid var(--border-hairline);
  font-size: 14px; color: var(--text-primary);
}
.table-card tbody tr:last-child td { border-bottom: none; }
.table-card tbody tr:hover { background: var(--surface-hover); }
.table-card .col-num { font-variant-numeric: tabular-nums; font-weight: 600; white-space: nowrap; }
.table-card .up { color: var(--up); }
.table-card .down { color: var(--down); }
.table-card .name-cell { font-weight: 500; }
.rank-badge {
  display: inline-flex; align-items: center; justify-content: center;
  width: 24px; height: 24px; border-radius: 50%;
  background: var(--surface-2); color: var(--text-secondary);
  font-size: 12px; font-weight: 700; font-variant-numeric: tabular-nums;
}

.briefing-card {
  background: var(--surface-1); border: 1px solid var(--border-hairline);
  border-radius: var(--radius-card); padding: 20px 24px; box-shadow: var(--shadow-card);
}
.briefing-top { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
.news-tag {
  color: var(--brand-accent); background: var(--brand-accent-soft);
  font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 999px; letter-spacing: 0.02em;
}
.briefing-summary { color: var(--text-primary); font-size: 14.5px; line-height: 1.8; letter-spacing: 0.01em; white-space: pre-line; }

.state-card {
  display: flex; align-items: center; gap: 10px;
  background: var(--surface-1); border: 1px solid var(--border-hairline);
  border-radius: var(--radius-card); padding: 16px 20px; box-shadow: var(--shadow-card);
  color: var(--text-secondary); font-size: 13.5px;
}
.state-card.is-error { color: var(--text-primary); }
.state-icon { color: var(--status-error); font-size: 18px; line-height: 1; }

.app-footer {
  color: var(--text-muted); font-size: 12px; text-align: center;
  border-top: 1px solid var(--border-hairline); padding-top: 20px; margin-top: 36px;
}

div.stButton > button {
  background: var(--surface-2); border: 1px solid var(--border-hairline-strong);
  color: var(--text-primary); border-radius: 999px; font-weight: 600; font-size: 13px; padding: 6px 18px;
}
div.stButton > button:hover { background: var(--surface-hover); border-color: var(--border-hairline-strong); color: var(--text-primary); }
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def render_header():
    now = datetime.now()
    date_str = f"{now.year}년 {now.month}월 {now.day}일 {WEEKDAY_KO[now.weekday()]}"
    st.markdown(
        f"""
        <div class="app-header">
          <div class="brand">
            <span class="brand-mark">◆</span>
            <h1>Daily Finance Insight</h1>
          </div>
          <div class="header-date">{escape(date_str)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_state_card(message, is_error=False):
    icon = "⚠" if is_error else "ℹ"
    cls = "is-error" if is_error else ""
    st.markdown(
        f"""
        <div class="state-card {cls}">
          <span class="state-icon">{icon}</span>
          <span>{escape(message)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=300, show_spinner=False)
def scrape_market_sum(top_n=10):
    """네이버 금융 시가총액 상위 종목을 스크래핑한다 (5분 캐시)."""
    url = "https://finance.naver.com/sise/sise_market_sum.naver"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36"
    }

    response = requests.get(url, headers=headers, timeout=10)
    response.raise_for_status()
    response.encoding = "euc-kr"  # 네이버 구(舊) 시세 페이지는 EUC-KR로 서비스된다.

    soup = BeautifulSoup(response.text, "html.parser")
    table = soup.find("table", attrs={"class": "type_2"})
    if not table:
        raise ValueError("주식 정보 테이블을 찾을 수 없습니다.")

    results = []
    for row in table.find("tbody").find_all("tr"):
        cols = row.find_all("td")
        if len(cols) <= 1:
            continue

        diff_parts = cols[3].text.split()
        diff_direction = diff_parts[0] if diff_parts else "-"
        diff_amount = diff_parts[1] if len(diff_parts) > 1 else "0"
        change_text = cols[4].text.strip()
        try:
            change_value = float(change_text.replace("%", "").replace("+", ""))
        except ValueError:
            change_value = 0.0

        results.append({
            "rank": cols[0].text.strip(),
            "name": cols[1].text.strip(),
            "price": cols[2].text.strip(),
            "diff_direction": diff_direction,
            "diff_amount": diff_amount,
            "change_text": change_text,
            "change_value": change_value,
            "market_cap": cols[6].text.strip(),
        })

        if len(results) >= top_n:
            break

    return results


def build_market_text(rows):
    """원본 스크립트와 동일한 포맷의 텍스트 블록을 만들어 LLM 프롬프트에 전달한다."""
    lines = ["순위 | 종목명 | 현재가 | 전일비 | 등락률 | 시가총액", "-" * 50]
    for row in rows:
        lines.append(
            f"{row['rank']} | {row['name']} | {row['price']}원 | "
            f"{row['diff_direction']} {row['diff_amount']} | {row['change_text']} | {row['market_cap']}억"
        )
    return "\n".join(lines)


@st.cache_data(ttl=300, show_spinner=False)
def get_ai_summary(market_data_text, model_name="gpt-5.5"):
    """LangChain + ChatOpenAI로 시장 요약을 생성한다 (동일 입력에 대해 5분 캐시)."""
    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "당신은 금융 시장 분석 전문가입니다. 제공된 국내 주식 시가총액 상위 종목들의 데이터를 "
            "바탕으로 핵심 요약을 작성해 주세요. 현재 전체적인 시장 흐름(상승세인지 하락세인지), "
            "눈에 띄는 특징을 가진 종목 등을 3줄 이내의 보기 쉬운 리스트 형식으로 분석해 주세요.",
        ),
        ("user", "여기 분석할 주식 시장 데이터입니다:\n\n{market_data}"),
    ])
    model = ChatOpenAI(model=model_name)
    chain = prompt | model | StrOutputParser()
    return chain.invoke({"market_data": market_data_text})


def render_stock_table(rows):
    body_rows = []
    for row in rows:
        cls = "up" if row["change_value"] >= 0 else "down"
        arrow = "▲" if row["change_value"] >= 0 else "▼"
        body_rows.append(
            "<tr>"
            f"<td><span class=\"rank-badge\">{escape(row['rank'])}</span></td>"
            f"<td class=\"name-cell\">{escape(row['name'])}</td>"
            f"<td class=\"col-num\">{escape(row['price'])}원</td>"
            f"<td class=\"col-num {cls}\">{arrow} {escape(row['diff_direction'])} {escape(row['diff_amount'])}</td>"
            f"<td class=\"col-num {cls}\">{escape(row['change_text'])}</td>"
            f"<td class=\"col-num\">{escape(row['market_cap'])}억</td>"
            "</tr>"
        )

    st.markdown(
        f"""
        <div class="table-card">
          <table>
            <thead>
              <tr>
                <th style="width:56px;">순위</th>
                <th>종목명</th>
                <th class="col-num">현재가</th>
                <th class="col-num">전일비</th>
                <th class="col-num">등락률</th>
                <th class="col-num">시가총액(억)</th>
              </tr>
            </thead>
            <tbody>{''.join(body_rows)}</tbody>
          </table>
        </div>
        """,
        unsafe_allow_html=True,
    )


render_header()

head_col, button_col = st.columns([6, 1])
with head_col:
    st.markdown(
        """
        <div class="section-head">
          <h2>국내 시가총액 TOP 10</h2>
          <span class="section-sub">출처: 네이버 금융 (실시간 스크래핑)</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
with button_col:
    st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)
    if st.button("새로고침"):
        scrape_market_sum.clear()
        get_ai_summary.clear()

market_text = None
try:
    with st.spinner("네이버 금융에서 시가총액 데이터를 가져오는 중..."):
        stock_rows = scrape_market_sum()
    render_stock_table(stock_rows)
    market_text = build_market_text(stock_rows)
except Exception as exc:  # noqa: BLE001 — 스크래핑 실패를 화면에 그대로 노출하기 위함
    render_state_card(f"데이터 로드 실패: {exc}", is_error=True)

st.markdown(
    """
    <div class="section-head">
      <h2>AI 시장 요약 분석</h2>
      <span class="section-sub">LangChain + OpenAI 기반 자동 분석</span>
    </div>
    """,
    unsafe_allow_html=True,
)

if not market_text:
    render_state_card("시가총액 데이터를 불러오지 못해 AI 분석을 실행할 수 없습니다.", is_error=True)
elif not os.getenv("OPENAI_API_KEY"):
    render_state_card(
        "OPENAI_API_KEY가 설정되지 않았습니다. 프로젝트 폴더에 .env 파일을 만들고 "
        "OPENAI_API_KEY=발급받은키 형식으로 추가한 뒤 새로고침 해주세요.",
        is_error=True,
    )
else:
    try:
        with st.spinner("AI가 시장 데이터를 분석하는 중..."):
            summary = get_ai_summary(market_text)
        st.markdown(
            f"""
            <div class="briefing-card">
              <div class="briefing-top"><span class="news-tag">AI 요약</span></div>
              <div class="briefing-summary">{escape(summary)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    except Exception as exc:  # noqa: BLE001 — API 오류를 화면에 그대로 노출하기 위함
        render_state_card(f"AI 분석 요청 실패: {exc}", is_error=True)

st.markdown(
    """
    <div class="app-footer">
      본 화면의 시가총액 데이터는 네이버 금융에서 실시간으로 수집되며,
      AI 요약은 참고용 정보로 투자 판단의 근거로 사용할 수 없습니다.
    </div>
    """,
    unsafe_allow_html=True,
)
