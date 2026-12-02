import streamlit as st

import config
from llm import stream_reply

# 1. 페이지 기본 설정
st.set_page_config(page_title=config.PAGE_TITLE, page_icon=config.PAGE_ICON, layout="centered")

st.title(config.TITLE)
st.caption(config.CAPTION)

# 2. 사이드바 설정 (API Key 및 모델/페르소나 변경)
with st.sidebar:
    st.header("🔑 기본 설정")
    groq_api_key = st.text_input("Groq API Key를 입력하세요", type="password")
    selected_model = st.selectbox("사용할 AI 모델 선택", config.MODEL_OPTIONS, index=0)

    st.markdown("---")
    st.header("🎭 AI 페르소나 설정")
    system_prompt = st.text_area("AI의 역할을 정의해 보세요:", value=config.SYSTEM_PROMPT, height=150)

    st.markdown("---")
    if st.button("🗑️ 대화 내용 초기화", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# 3. 대화 기록(Session State) 초기화
if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": config.GREETING}]

# 4. 화면에 기존 대화 기록 출력
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# 5. 사용자 채팅 입력 및 AI 응답 처리
if prompt := st.chat_input(config.INPUT_PLACEHOLDER):

    # API 키 확인
    if not groq_api_key:
        st.warning("⚠️ 먼저 왼쪽 사이드바에 Groq API Key를 입력해 주세요!")
        st.stop()

    # 5-1. 사용자 메시지 화면 표시 및 세션 저장
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 5-2. AI 응답을 글자가 흘러나오듯 표시 (스트리밍)
    with st.chat_message("assistant"):
        try:
            reply = st.write_stream(
                stream_reply(groq_api_key, selected_model, system_prompt, st.session_state.messages)
            )
            st.session_state.messages.append({"role": "assistant", "content": reply})
        except Exception as e:
            st.error(f"에러가 발생했습니다: {e}")
