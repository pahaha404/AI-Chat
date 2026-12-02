import base64
import html
import io
import time

import streamlit as st
from PIL import Image, ImageOps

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
.photo { width: 300px; height: 400px; object-fit: cover; display: block; }
.photo-empty {
    width: 300px; height: 400px; background: #d4d4d4; color: #7a7a7a;
    display: flex; align-items: center; justify-content: center;
    text-align: center; font-size: 13px; line-height: 1.6;
}

/* 말풍선: 몸통과 꼬리가 한 줄로 이어진 SVG 위에 글씨를 얹는다 */
.bubble { position: relative; width: 100%; max-width: 340px; aspect-ratio: 300 / 210; margin-top: 8px; }
.bubble-shape { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
.bubble-text {
    position: absolute; left: 18%; right: 10%; top: 12%; bottom: 28%;
    display: flex; align-items: center; justify-content: center;
    text-align: center; color: #111; font-size: 17px; line-height: 1.5; word-break: keep-all;
}

/* 입력 카드 */
.st-key-input_card { background: #fff; padding: 70px 40px 24px; margin-top: 110px; }

/* 맨 아래 설명 */
.page-footer {
    margin-top: 45vh; padding-bottom: 24px; text-align: center;
    color: #a0a0a0; font-size: 12px; line-height: 1.7;
}
</style>
""",
    unsafe_allow_html=True,
)

BUBBLE_SVG = (
    "<svg class='bubble-shape' viewBox='0 0 300 210' preserveAspectRatio='none'>"
    "<path d='M 125 169.2 A 135 82 0 1 0 82.5 157.2 Q 70 190 38 204 Q 95 192 125 169.2 Z' "
    "fill='#fff' stroke='#111' stroke-width='5' stroke-linejoin='round' vector-effect='non-scaling-stroke'/>"
    "</svg>"
)


@st.cache_data
def read_photo(path):
    """사진을 3:4로 잘라 작게 줄인 뒤 base64 글자로 바꾼다 (원본 파일은 안 건드림)."""
    with Image.open(path) as img:
        small = ImageOps.fit(img.convert("RGB"), config.PHOTO_SIZE)
    buf = io.BytesIO()
    small.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode()


def find_photo(name):
    """images 폴더에서 '이름.확장자' 사진을 찾는다."""
    for ext in config.IMAGE_EXTS:
        path = config.IMAGE_DIR / f"{name}{ext}"
        if path.exists():
            return path
    return None


def ai_faces():
    """AI가 고를 수 있는 표정 = images 폴더 사진 이름들 (정해진 대답 전용 사진은 뺀다)."""
    names = sorted(
        p.stem for p in config.IMAGE_DIR.iterdir()
        if p.suffix.lower() in config.IMAGE_EXTS and p.stem not in lines.ONLY_FOR_FIXED
    )
    return names or config.FALLBACK_EMOTIONS


def photo_html(name):
    """표정 이름 → 사진 HTML. 사진이 없으면 회색 빈칸."""
    path = find_photo(name)
    if path:
        data = read_photo(str(path))
        return f"<div class='photo-wrap'><img class='photo' src='data:image/jpeg;base64,{data}'></div>"
    return f"<div class='photo-wrap'><div class='photo-empty'>{name}<br>images/{name}.jpg</div></div>"


def bubble_html(text):
    body = html.escape(text).replace(chr(10), "<br>")
    return f"<div class='bubble'>{BUBBLE_SVG}<div class='bubble-text'>{body}</div></div>"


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

    prev_emotion = last.get("emotion")
    st.session_state.messages.append({"role": "user", "content": prompt})
    bubble_slot.markdown(bubble_html("…"), unsafe_allow_html=True)

    faces = ai_faces()
    system_prompt = "\n\n".join([
        config.SYSTEM_PROMPT.format(ambiguous=config.AMBIGUOUS_LINE),
        build_line_guide(lines.SITUATIONS),
        config.FACE_RULE.format(names=", ".join(faces)),
    ])

    try:
        chunks = stream_reply(api_key, config.MODEL, system_prompt, st.session_state.messages, lines.EXAMPLES)
        emotion, rest = split_emotion(chunks, faces, config.DEFAULT_EMOTION)

        # AI 대답을 끝까지 받아 놓고 검사한 다음 말풍선에 찍는다
        answer = "".join(rest).strip()

        # 설명을 늘어놓았으면 (너무 길면) 정해진 반응으로 바꾼다
        if len(answer) > config.MAX_REPLY_CHARS:
            emotion, answer = config.TOO_LONG_EMOTION, config.TOO_LONG_LINE

        # 화가 연속으로 나오면 다음 단계(맞짱)로: AI 대사 대신 정해진 대사
        step = lines.ESCALATIONS.get(emotion)
        if step and prev_emotion in (emotion, step["다음"]):
            emotion, answer = step["다음"], step["대사"]

        rest = [answer]

        photo_slot.markdown(photo_html(emotion), unsafe_allow_html=True)
        reply = type_out(rest)
        st.session_state.messages.append({"role": "assistant", "content": reply, "emotion": emotion})
    except Exception as e:
        st.session_state.messages.pop()  # 실패한 질문은 기록에서 뺀다
        bubble_slot.markdown(bubble_html("…뭔가 꼬였다. 다시 말해 봐."), unsafe_allow_html=True)
        st.toast(f"에러: {e}")
