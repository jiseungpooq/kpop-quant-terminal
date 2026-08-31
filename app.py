import streamlit as st
import pandas as pd
import requests
import time
import plotly.express as px
import zipfile
import io
import xml.etree.ElementTree as ET
import yfinance as yf
import datetime
import google.generativeai as genai

# =====================================================================
# 1. 페이지 설정 및 하이엔드 핀테크 CSS (슈퍼 커스텀)
# =====================================================================
st.set_page_config(page_title="K-Pop Quant Terminal", page_icon="📈", layout="wide", initial_sidebar_state="collapsed")

custom_css = """
<style>
    /* 전체 배경: 눈이 편안한 웜그레이 */
    [data-testid="stAppViewContainer"] {
        background-color: #F7F9FC; 
    }
    
    /* 기본 UI 숨김 */
    #MainMenu, footer, header, [data-testid="collapsedControl"] {visibility: hidden; display: none;}
    .block-container { padding-top: 3rem; padding-bottom: 2rem; max-width: 1200px; }
    
    /* 카드 디자인: 다중 그림자와 글래스모피즘 엣지 */
    div[data-testid="metric-container"] {
        background-color: #FFFFFF;
        border-radius: 20px; 
        padding: 24px;
        border: 1px solid rgba(255, 255, 255, 0.8);
        box-shadow: 0 4px 6px rgba(0,0,0,0.02), 0 10px 20px rgba(0,0,0,0.04);
        transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
    }
    
    /* 호버(Hover) 시 3D 솟아오름 효과 */
    div[data-testid="metric-container"]:hover { 
        transform: translateY(-5px); 
        box-shadow: 0 10px 15px rgba(0,0,0,0.04), 0 20px 30px rgba(0,0,0,0.06);
    }
    
    /* 타이포그래피 위계 정렬 */
    [data-testid="stMetricValue"] {
        font-size: 2rem !important; 
        font-weight: 800 !important; 
        color: #111827 !important;
        letter-spacing: -0.05rem;
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.95rem !important;
        font-weight: 600 !important;
        color: #6B7280 !important;
    }
    [data-testid="stMetricDelta"] {
        font-size: 1rem !important;
        font-weight: 700 !important;
    }

    /* 노션 리서치 아코디언 카드 (입체감 부여) */
    [data-testid="stExpander"] {
        background-color: #FFFFFF;
        border-radius: 16px;
        border: 1px solid #E5E7EB;
        box-shadow: 0 2px 4px rgba(0,0,0,0.01);
        margin-bottom: 12px;
        transition: transform 0.2s ease;
    }
    [data-testid="stExpander"]:hover {
        border-color: #D1D5DB;
    }

    /* 탭 디자인 고도화 */
    button[data-baseweb="tab"] { 
        font-size: 1.15rem; 
        font-weight: 700; 
        padding: 1.5rem 1rem 1rem 1rem; 
        color: #9CA3AF;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        color: #111827;
    }
    
    /* 프리미엄 AI 리포트 생성 버튼 */
    div.stButton > button {
        background: linear-gradient(135deg, #4F46E5 0%, #7C3AED 100%);
        color: white !important;
        border: none;
        border-radius: 12px;
        padding: 0.75rem 0;
        font-weight: 700;
        font-size: 1.1rem;
        box-shadow: 0 4px 14px 0 rgba(124, 58, 237, 0.39);
        transition: all 0.3s ease;
    }
    div.stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(124, 58, 237, 0.5);
    }

    /* 푸터 */
    .custom-footer { 
        text-align: center; margin-top: 100px; padding-top: 24px; 
        border-top: 1px solid #E5E7EB; color: #9CA3AF; font-size: 0.85rem; font-weight: 500;
    }
</style>
"""
st.markdown(custom_css, unsafe_allow_html=True)

st.markdown("<h2 style='font-weight: 800; color: #111827; letter-spacing: -0.05rem;'>📈 K-Pop Quant Terminal</h2>", unsafe_allow_html=True)
st.markdown("<span style='color: #6B7280; font-size: 1.05rem; font-weight: 500;'>엔터 4대 기획사 실시간 밸류에이션 및 AI 펀더멘털 리서치</span>", unsafe_allow_html=True)
st.write("")
st.write("")

# =====================================================================
# 2. 데이터 수집 함수 (Yahoo, DART, Notion)
# =====================================================================
@st.cache_data(ttl=600) 
def get_stock_info():
    tickers = {'하이브': '352820.KS', '에스엠': '041510.KQ', 'JYP Ent.': '035900.KQ', '와이지엔터테인먼트': '122870.KQ'}
    stock_data = []
    for name, ticker_symbol in tickers.items():
        try:
            ticker = yf.Ticker(ticker_symbol)
            hist = ticker.history(period="2d")
            if len(hist) >= 2:
                curr_price, prev_price = hist['Close'].iloc[-1], hist['Close'].iloc[-2]
                diff = curr_price - prev_price
                pct_change = (diff / prev_price) * 100
            else:
                curr_price, diff, pct_change = hist['Close'].iloc[-1], 0, 0
            mcap = ticker.info.get('marketCap', 0)
            mcap_num = int(mcap / 100000000) if mcap else 0
            stock_data.append({'기업명': name, '현재가': int(curr_price), '대비': int(diff), '등락률': round(pct_change, 2), '시가총액_숫자': mcap_num, '시가총액': f"{mcap_num:,}억 원" if mcap else "조회 불가"})
        except:
            pass
    return stock_data

@st.cache_data(ttl=86400) 
def get_fundamental_data(key, target_year):
    url_corp = f"https://opendart.fss.or.kr/api/corpCode.xml?crtfc_key={key}"
    res = requests.get(url_corp)
    mapping, target = {}, {'352820': '하이브', '041510': '에스엠', '035900': 'JYP Ent.', '122870': '와이지엔터테인먼트'}
    with zipfile.ZipFile(io.BytesIO(res.content)) as z:
        with z.open('CORPCODE.xml') as f:
            tree = ET.parse(f)
            for corp in tree.getroot().findall('list'):
                stock = corp.find('stock_code').text
                if stock and stock.strip() in target:
                    mapping[target[stock.strip()]] = corp.find('corp_code').text
    
    results = []
    for corp_name, corp_code in mapping.items():
        url_fn = "https://opendart.fss.or.kr/api/fnlttSinglAcnt.json"
        params = {'crtfc_key': key, 'corp_code': corp_code, 'bsns_year': target_year, 'reprt_code': '11011'}
        response = requests.get(url_fn, params=params).json()
        if response.get('status') == '000': 
            df_cfs = pd.DataFrame(response['list'])
            df_cfs = df_cfs[df_cfs['fs_div'] == 'CFS'] 
            try:
                rev = int(int(df_cfs[df_cfs['account_nm'] == '매출액']['thstrm_amount'].values[0].replace(',', '')) / 100000000)
                op = int(int(df_cfs[df_cfs['account_nm'] == '영업이익']['thstrm_amount'].values[0].replace(',', '')) / 100000000)
                results.append({'기업명': corp_name, '매출액(억원)': rev, '영업이익(억원)': op, '영업이익률(%)': round((op / rev) * 100, 1)})
            except:
                pass
        time.sleep(0.5)
    return results

@st.cache_data(ttl=600)
def get_notion_research(token, page_id):
    headers = {"Authorization": f"Bearer {token}", "Notion-Version": "2022-06-28"}
    research_list = []
    
    def extract_blocks(block_id, is_target=False, depth=0, current_doc=None):
        url = f"https://api.notion.com/v1/blocks/{block_id}/children"
        res = requests.get(url, headers=headers)
        if res.status_code != 200: return
        
        for block in res.json().get("results", []):
            b_type = block.get("type")
            if b_type == "child_page":
                title = block["child_page"].get("title", "")
                if "[엔터기업분석]" in title:
                    new_doc = {"title": title.replace("[엔터기업분석]", "").strip(), "content": ""}
                    research_list.append(new_doc)
                    extract_blocks(block["id"], is_target=True, depth=depth+1, current_doc=new_doc)
            elif is_target and b_type in ["paragraph", "heading_1", "heading_2", "heading_3", "bulleted_list_item", "quote"]:
                text_str = "".join([t.get("plain_text", "") for t in block[b_type].get("rich_text", [])])
                if text_str.strip() and current_doc is not None:
                    current_doc["content"] += text_str + "\n"
            elif block.get("has_children") and b_type != "child_page":
                extract_blocks(block["id"], is_target=is_target, depth=depth+1, current_doc=current_doc)
                
    extract_blocks(page_id)
    return research_list

# =====================================================================
# 3. 키 세팅 및 상단 전광판
# =====================================================================
try:
    dart_key = st.secrets["DART_API_KEY"]
    gemini_key = st.secrets["GEMINI_API_KEY"]
    notion_token = st.secrets["NOTION_TOKEN"]
    notion_page_id = st.secrets["NOTION_PAGE_ID"].replace('"', '').replace("'", "")
except:
    st.error("비밀 금고 세팅에 문제가 있습니다.")
    st.stop()

stock_info = get_stock_info()
if stock_info:
    cols = st.columns(4)
    for i, stock in enumerate(stock_info):
        with cols[i]:
            st.metric(label=f"{stock['기업명']} (시총: {stock['시가총액']})", value=f"{stock['현재가']:,} 원", delta=f"{stock['대비']:,} 원 ({stock['등락률']}%)")
st.write("")
st.write("")

# =====================================================================
# 4. 4단 탭 (데이터 + 리서치 + AI)
# =====================================================================
tab1, tab2, tab3, tab4 = st.tabs(["📊 펀더멘털 분석", "📈 밸류에이션 점유율", "📝 애널리스트 뷰(Notion)", "🤖 종합 AI 리포트"])

recent_year = str(datetime.datetime.now().year - 1) if datetime.datetime.now().month >= 4 else str(datetime.datetime.now().year - 2)
fundamental_results = get_fundamental_data(dart_key, recent_year) if dart_key else []
notion_research = get_notion_research(notion_token, notion_page_id) if notion_token else []

with tab1:
    st.write("")
    if fundamental_results:
        df_final = pd.DataFrame(fundamental_results).sort_values(by='영업이익률(%)', ascending=False).reset_index(drop=True)
        df_final.index += 1
        col1, col2 = st.columns([1, 1.2], gap="large")
        with col1:
            st.markdown(f"**{recent_year}년 결산 연결재무제표 기준 (단위: 억원)**")
            st.dataframe(df_final, use_container_width=True)
        with col2:
            fig_opm = px.bar(df_final, x='기업명', y='영업이익률(%)', color='기업명', text='영업이익률(%)', color_discrete_sequence=px.colors.qualitative.Pastel)
            fig_opm.update_traces(textposition='outside', marker_line_width=0, opacity=0.9, textfont=dict(weight="bold"))
            fig_opm.update_layout(showlegend=False, plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', margin=dict(l=0, r=0, t=10, b=0))
            st.plotly_chart(fig_opm, use_container_width=True)

with tab2:
    st.write("")
    if stock_info:
        df_stock = pd.DataFrame(stock_info)
        col1, col2 = st.columns([1.2, 1], gap="large")
        with col1:
            fig_pie = px.pie(df_stock, values='시가총액_숫자', names='기업명', hole=0.5, color_discrete_sequence=px.colors.qualitative.Pastel)
            fig_pie.update_traces(textposition='inside', textinfo='percent+label', marker=dict(line=dict(color='#FFFFFF', width=2)))
            fig_pie.update_layout(plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', margin=dict(l=0, r=0, t=10, b=0))
            st.plotly_chart(fig_pie, use_container_width=True)
        with col2:
            st.markdown("**실시간 시가총액 (Yahoo Finance)**")
            st.dataframe(df_stock[['기업명', '현재가', '등락률', '시가총액']], use_container_width=True, hide_index=True)

with tab3:
    st.write("")
    st.markdown("<h4 style='font-weight: 700; color: #111827;'>📝 박지승 애널리스트 리서치 아카이브 (실시간 연동)</h4>", unsafe_allow_html=True)
    if notion_research:
        for doc in notion_research:
            with st.expander(f"📌 {doc['title']}"):
                st.write(doc['content'])
    else:
        st.info("노션에서 불러올 수 있는 엔터기업분석 리포트가 없습니다.")

with tab4:
    st.write("")
    st.markdown("<h4 style='font-weight: 700; color: #111827;'>🤖 Human-in-the-Loop 퀀트 리포트</h4>", unsafe_allow_html=True)
    st.caption("실시간 시장 데이터, DART 펀더멘털, 그리고 노션 리서치 인사이트를 종합하여 Gemini가 도출한 최종 의견입니다.")
    st.write("")
    
    if st.button("✨ 데이터 + 리서치 종합 AI 리포트 생성", use_container_width=True):
        if gemini_key and stock_info and fundamental_results:
            genai.configure(api_key=gemini_key)
            model = genai.GenerativeModel('gemini-3.6-flash')
            
            research_text = "\n\n".join([f"[{d['title']}]\n{d['content']}" for d in notion_research])
            
            with st.spinner("AI가 지승님의 노션 인사이트와 재무 데이터를 융합 분석 중입니다..."):
                prompt = f"""
                당신은 퀀트 애널리스트입니다. 다음 3가지 데이터를 융합해 리포트를 작성하세요.
                
                [1. 실시간 주가 및 시총 데이터] {stock_info}
                [2. DART 재무 수익성 데이터] {fundamental_results}
                [3. 담당 리서처(박지승)의 정성적 분석 노트] {research_text}
                
                형식:
                ### 📊 거시적 펀더멘털 & 밸류에이션 코멘트
                (데이터 1, 2를 바탕으로 현재 시장 밸류에이션 평가)
                
                ### 💡 애널리스트 인사이트 종합
                (데이터 3에 담긴 박지승 리서처의 의견 중 가장 핵심적인 리스크나 기회 요인을 1~2개 꼽아 요약하고 동의 또는 보완 의견 제시)
                
                ### 🎯 최종 투자 전략
                (정량적 저평가 매력과 정성적 이슈를 종합한 결론)
                """
                try:
                    response = model.generate_content(prompt)
                    st.info(response.text)
                except Exception as e:
                    st.error(f"오류: {e}")

# =====================================================================
# 5. 미니멀 하단 푸터
# =====================================================================
st.markdown(
    """
    <div class="custom-footer">
        <strong>Developed by Ji-seung Park</strong><br>
        Myongji Univ. Economics | Data Analytics & Quant Research Project
    </div>
    """, unsafe_allow_html=True
)