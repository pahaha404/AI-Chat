import base64
import html
import time

import streamlit as st

import config
import lines
from llm import build_line_guide, find_fixed_reply, split_emotion, stream_reply

# 1. 페이지 기본 설정
st.set_page_config(page_title=config.PAGE_TITLE, page_icon=config.PAGE_ICON, layout="centered")

# 2. 화면 스타일
st.markdown(
    """
<style>
.stApp { background: #ececec; }
header[data-testid="stHeader"], #MainMenu, footer { display: none; }
.block-container { padding-top: 3rem; }

/* 가운데 표정 사진 */
.photo-wrap { display: flex; justify-content: flex-end; }
.photo { width: 210px; height: 280px; object-fit: cover; display: block; }
.photo-empty {
    width: 210px; height: 280px; background: #d4d4d4; color: #7a7a7a;
    display: flex; align-items: center; justify-content: center;
    text-align: center; font-size: 13px; line-height: 1.6;
}

/* 말풍선 */
.bubble {
    position: relative; background: #fff; border: 5px solid #111; border-radius: 50%;
    max-width: 240px; min-height: 150px; padding: 30px 32px; margin-top: 18px;
    display: flex; align-items: center; justify-content: center;
    text-align: center; color: #111; font-size: 16px; line-height: 1.5; word-break: keep-all;
}
.bubble::before {
    content: ""; position: absolute; left: 34px; bottom: -34px;
    border-top: 40px solid #111; border-right: 34px solid transparent;
    transform: rotate(18deg);
}
.bubble::after {
    content: ""; position: absolute; left: 40px; bottom: -20px;
    border-top: 28px solid #fff; border-right: 22px solid transparent;
    transform: rotate(18deg);
}

/* 입력 카드 */
.st-key-input_card { background: #fff; padding: 70px 40px 24px; margin-top: 48px; }

/* 맨 아래 설명 */
.page-footer {
    margin-top: 45vh; padding-bottom: 24px; text-align: center;
    color: #a0a0a0; font-size: 12px; line-height: 1.7;
}
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_data
def read_photo(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def photo_html(emotion):
    """표정 이름 → 사진 HTML. 사진이 없으면 회색 빈칸."""
    name = config.EMOTIONS.get(emotion, config.EMOTIONS[config.DEFAULT_EMOTION])
    for ext, mime in (("png", "image/png"), ("jpg", "image/jpeg"), ("jpeg", "image/jpeg"), ("webp", "image/webp")):
        path = config.IMAGE_DIR / f"{name}.{ext}"
        if path.exists():
            data = read_photo(str(path))
            return f"<div class='photo-wrap'><img class='photo' src='data:{mime};base64,{data}'></div>"
    return f"<div class='photo-wrap'><div class='photo-empty'>{emotion}<br>images/{name}.png</div></div>"


def bubble_html(text):
    return f"<div class='bubble'>{html.escape(text).replace(chr(10), '<br>')}</div>"


def get_api_key():
    """Streamlit Secrets 에서 GROQ_API_KEY 를 읽는다."""
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return None


# 3. 대화 기록 초기화 (AI가 앞의 대화를 기억하도록 저장만 하고, 화면엔 마지막 한마디만 보여 준다)
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": config.GREETING, "emotion": config.GREETING_EMOTION}
    ]

last = next(m for m in reversed(st.session_state.messages) if m["role"] == "assistant")

# 4. 가운데: 표정 사진 + 말풍선
col_photo, col_bubble = st.columns([1.15, 1], gap="medium")
with col_photo:
    photo_slot = st.empty()
with col_bubble:
    bubble_slot = st.empty()

photo_slot.markdown(photo_html(last["emotion"]), unsafe_allow_html=True)
bubble_slot.markdown(bubble_html(last["content"]), unsafe_allow_html=True)

# 5. 아래: 입력 카드
with st.container(key="input_card"):
    prompt = st.chat_input(config.INPUT_PLACEHOLDER)

# 6. 맨 아래: 회색 작은 설명
st.markdown(
    f"<div class='page-footer'>{config.FOOTER_TITLE}<br>{config.FOOTER_TEXT}</div>",
    unsafe_allow_html=True,
)

def type_out(pieces):
    """말풍선에 한 글자씩 찍고, 다 찍은 문장을 돌려준다."""
    text = ""
    for piece in pieces:
        for ch in piece:
            text += ch
            bubble_slot.markdown(bubble_html(text), unsafe_allow_html=True)
            if config.TYPING_DELAY:
                time.sleep(config.TYPING_DELAY)
    return text.strip()


# 7. 입력이 들어오면: 표정 먼저 바꾸고, 말풍선에 한 글자씩
if prompt:
    # 7-1. 정해진 대답에 걸리면 AI 없이 바로 대답 (lines.py 의 FIXED_REPLIES)
    counts = st.session_state.setdefault("fixed_counts", {})
    fixed = find_fixed_reply(prompt, lines.FIXED_REPLIES, counts)
    if fixed:
        emotion, line = fixed
        st.session_state.messages.append({"role": "user", "content": prompt})
        photo_slot.markdown(photo_html(emotion), unsafe_allow_html=True)
        reply = type_out([line])
        st.session_state.messages.append({"role": "assistant", "content": reply, "emotion": emotion})
        st.stop()

    # 7-2. 나머지는 AI가 상황별 대사 목록을 참고해서 대답
    api_key = get_api_key()
    if not api_key:
        bubble_slot.markdown(bubble_html("API 키가 설정 안 됐어."), unsafe_allow_html=True)
        st.stop()

    st.session_state.messages.append({"role": "user", "content": prompt})
    bubble_slot.markdown(bubble_html("…"), unsafe_allow_html=True)

    system_prompt = "\n\n".join([
        config.SYSTEM_PROMPT,
        build_line_guide(lines.SITUATIONS),
        config.FACE_RULE.format(names=", ".join(config.EMOTIONS)),
    ])

    try:
        chunks = stream_reply(api_key, config.MODEL, system_prompt, st.session_state.messages)
        emotion, rest = split_emotion(chunks, config.EMOTIONS, config.DEFAULT_EMOTION)
        photo_slot.markdown(photo_html(emotion), unsafe_allow_html=True)

        reply = type_out(rest)
        st.session_state.messages.append({"role": "assistant", "content": reply, "emotion": emotion})
    except Exception as e:
        st.session_state.messages.pop()  # 실패한 질문은 기록에서 뺀다
        bubble_slot.markdown(bubble_html("…뭔가 꼬였다. 다시 말해 봐."), unsafe_allow_html=True)
        st.toast(f"에러: {e}")
