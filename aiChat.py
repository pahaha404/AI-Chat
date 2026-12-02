import streamlit as st

import config
from llm import split_emotion, stream_reply


def find_face(emotion):
    """표정 이름 → 사진 경로. 사진이 없으면 이모지를 돌려준다."""
    info = config.EMOTIONS.get(emotion, config.EMOTIONS[config.DEFAULT_EMOTION])
    for ext in ("png", "jpg", "jpeg", "webp"):
        path = config.IMAGE_DIR / f"{info['file']}.{ext}"
        if path.exists():
            return str(path)
    return info["emoji"]


def show_big_face(slot, emotion):
    """사이드바 맨 위에 지금 표정을 크게 보여 준다."""
    face = find_face(emotion)
    with slot.container():
        if face.endswith(("png", "jpg", "jpeg", "webp")):
            st.image(face)
        else:
            st.markdown(
                f"<div style='font-size:120px;text-align:center;line-height:1.2'>{face}</div>",
                unsafe_allow_html=True,
            )
        st.caption(f"지금 표정: {emotion}")


# 1. 페이지 기본 설정
st.set_page_config(page_title=config.PAGE_TITLE, page_icon=config.PAGE_ICON, layout="centered")

st.title(config.TITLE)
st.caption(config.CAPTION)

# 2. 대화 기록(Session State) 초기화
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": config.GREETING, "emotion": config.GREETING_EMOTION}
    ]

# 3. 사이드바 설정 (표정 사진, API Key, 모델/페르소나 변경)
with st.sidebar:
    face_slot = st.empty()
    last_emotion = next(
        (m["emotion"] for m in reversed(st.session_state.messages) if m.get("emotion")),
        config.DEFAULT_EMOTION,
    )
    show_big_face(face_slot, last_emotion)

    st.markdown("---")
    st.header("🔑 기본 설정")
    groq_api_key = st.text_input("Groq API Key를 입력하세요", type="password")
    selected_model = st.selectbox("사용할 AI 모델 선택", config.MODEL_OPTIONS, index=0)

    with st.expander("🎭 AI 페르소나 설정"):
        persona = st.text_area("AI의 역할을 정의해 보세요:", value=config.SYSTEM_PROMPT, height=200)

    st.markdown("---")
    if st.button("🗑️ 대화 내용 초기화", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# 표정 규칙은 페르소나를 고쳐도 항상 붙는다
system_prompt = persona + "\n\n" + config.FACE_RULE.format(names=", ".join(config.EMOTIONS))

# 4. 화면에 기존 대화 기록 출력 (답변마다 그때 표정이 아바타로 나온다)
for msg in st.session_state.messages:
    avatar = find_face(msg["emotion"]) if msg.get("emotion") else None
    with st.chat_message(msg["role"], avatar=avatar):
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

    # 5-2. 답변 맨 앞의 표정 태그를 먼저 읽고, 사진을 바꾼 뒤 답변을 흘려 보낸다
    try:
        chunks = stream_reply(groq_api_key, selected_model, system_prompt, st.session_state.messages)
        emotion, rest = split_emotion(chunks, config.EMOTIONS, config.DEFAULT_EMOTION)
        show_big_face(face_slot, emotion)

        with st.chat_message("assistant", avatar=find_face(emotion)):
            reply = st.write_stream(rest)
        st.session_state.messages.append({"role": "assistant", "content": reply, "emotion": emotion})
    except Exception as e:
        st.error(f"에러가 발생했습니다: {e}")
