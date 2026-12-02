import base64
import html
import io
import re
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
.block-container { padding-top: 1.2rem; padding-bottom: 2rem; }

/* 맨 위: 목숨 + 호감도 */
.hud {
    display: flex; justify-content: space-between; align-items: center;
    margin-bottom: 14px; color: #555; font-size: 13px;
}
.lives { font-size: 20px; letter-spacing: 3px; }
.lives span { display: inline-block; }
.lives .lost { opacity: 0.2; }

/* 목숨 잃을 때: 하트가 깨지고, 화면이 빨갛게 번쩍, 크게 -1, 사진·말풍선이 흔들림 */
.lives .breaking { animation: heart-break 1.3s ease-in forwards; }
@keyframes heart-break {
    0%   { transform: scale(1); opacity: 1; }
    15%  { transform: scale(2) rotate(-14deg); }
    30%  { transform: scale(2) rotate(14deg); }
    45%  { transform: scale(1.8) rotate(-10deg); opacity: 1; }
    100% { transform: translateY(22px) scale(1) rotate(25deg); opacity: 0.2; }
}
.hit-flash {
    position: fixed; inset: 0; background: #ff1f3d; pointer-events: none; z-index: 9999;
    opacity: 0; animation: hit-flash 0.8s ease-out;
}
@keyframes hit-flash { 0% { opacity: 0; } 12% { opacity: 0.55; } 100% { opacity: 0; } }
.hit-text {
    position: fixed; left: 50%; top: 42%; z-index: 10000; pointer-events: none; white-space: nowrap;
    font-size: 76px; font-weight: 900; color: #fff; text-shadow: 0 5px 0 #111, 0 0 28px #ff1f3d;
    opacity: 0; animation: hit-text 1.5s ease-out;
}
@keyframes hit-text {
    0%   { opacity: 0; transform: translate(-50%, -50%) scale(0.4); }
    18%  { opacity: 1; transform: translate(-50%, -50%) scale(1.3); }
    65%  { opacity: 1; transform: translate(-50%, -60%) scale(1); }
    100% { opacity: 0; transform: translate(-50%, -110%) scale(1); }
}
@keyframes shake {
    0%, 100% { transform: translateX(0); }
    12% { transform: translateX(-16px); } 26% { transform: translateX(14px); }
    40% { transform: translateX(-10px); } 54% { transform: translateX(8px); }
    68% { transform: translateX(-4px); }  82% { transform: translateX(2px); }
}
.aff { display: flex; align-items: center; gap: 10px; }
.aff-bar { width: 170px; height: 10px; background: #d4d4d4; border-radius: 6px; overflow: hidden; }
.aff-fill { height: 100%; background: #e0457b; transition: width 0.4s; }

/* 가운데 표정 사진 */
.photo-wrap { display: flex; justify-content: flex-end; }
.photo { height: min(400px, 46vh); width: auto; aspect-ratio: 3 / 4; object-fit: cover; display: block; }
.photo-empty {
    height: min(400px, 46vh); aspect-ratio: 3 / 4; background: #d4d4d4; color: #7a7a7a;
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
.st-key-input_card { background: #fff; padding: 30px 28px 22px; margin-top: 16px; }
.end-banner { text-align: center; font-size: 18px; font-weight: 700; color: #111; margin-bottom: 18px; }

/* 맨 아래 설명 */
.page-footer {
    margin-top: 24vh; padding-bottom: 24px; text-align: center;
    color: #a0a0a0; font-size: 12px; line-height: 1.7;
}

/* 시작 화면 (게임 타이틀) */
.st-key-title_screen {
    max-width: 560px; margin: 3vh auto 0; background: #fff; border: 5px solid #111;
    border-radius: 28px; box-shadow: 8px 8px 0 #111; padding: 30px 34px 24px; text-align: center;
}
.t-sub { color: #e0457b; font-weight: 800; letter-spacing: 4px; font-size: 13px; }
.t-main { font-size: 36px; font-weight: 900; color: #111; margin: 6px 0 14px; line-height: 1.2; }
.t-mission { color: #333; font-size: 15px; line-height: 1.6; margin-bottom: 16px; word-break: keep-all; }
.t-warn {
    background: #fff0f4; border: 3px dashed #e0457b; border-radius: 14px; padding: 12px 16px;
    text-align: left; color: #333; font-size: 14px; line-height: 1.6; word-break: keep-all;
}
.t-warn b { display: block; color: #e0457b; margin-bottom: 4px; }
.t-warn p { margin: 0 0 6px; }
.t-rules { text-align: left; color: #444; font-size: 13.5px; line-height: 1.7; margin: 14px 0 18px; padding-left: 4px; list-style: none; }
.st-key-title_screen button {
    background: #e0457b; border: 4px solid #111; border-radius: 14px;
    box-shadow: 4px 4px 0 #111; padding: 10px 0;
}
.st-key-title_screen button:hover { background: #c93a6b; border-color: #111; }
.st-key-title_screen button p { color: #fff; font-size: 20px; font-weight: 800; }
.t-foot { color: #a0a0a0; font-size: 12px; margin-top: 12px; }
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


def hud_html(breaking=False):
    """목숨(하트)과 호감도 게이지. 랩을 해 주는 기준선은 일부러 안 그린다.
    breaking=True 면 방금 잃은 하트가 💔로 깨지는 애니메이션을 한다."""
    s = st.session_state
    lost = config.LIVES - s.lives
    hearts = "<span>❤️</span>" * s.lives
    if breaking and lost:
        hearts += "<span class='breaking'>💔</span>" + "<span class='lost'>❤️</span>" * (lost - 1)
    else:
        hearts += "<span class='lost'>❤️</span>" * lost
    percent = round(100 * s.affection / config.AFFECTION_MAX)
    return (
        f"<div class='hud'><div class='lives'>{hearts}</div>"
        f"<div class='aff'>호감도<div class='aff-bar'><div class='aff-fill' style='width:{percent}%'></div></div></div></div>"
    )


HIT_FX = (
    "<style>[data-testid='stHorizontalBlock'], .hud { animation: shake 0.55s ease-out; }</style>"
    "<div class='hit-flash'></div><div class='hit-text'>💔 -1</div>"
)


def is_broken(answer):
    """AI가 영어로 거절했거나('I'm sorry…') 'AI라서 못 해' 같은 말을 했는지."""
    if not re.search(r"[가-힣]", answer):
        return True
    low = answer.lower()
    return any(word.lower() in low for word in config.BROKEN_WORDS)


def get_api_key():
    """Streamlit Secrets 에서 GROQ_API_KEY 를 읽는다."""
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return None


def reset_game():
    s = st.session_state
    s.messages = [{"role": "assistant", "content": config.GREETING, "emotion": config.GREETING_EMOTION}]
    s.fixed_counts = {}
    s.affection = 0
    s.lives = config.LIVES
    s.game = "play"  # play(진행 중) / clear(랩 성공) / over(목숨 다 잃음)


def show_title():
    """게임 시작 화면: 주의사항과 게임 방법을 보여 주고, 버튼을 눌러야 게임이 열린다."""
    with st.container(key="title_screen"):
        warn = "".join(f"<p>{html.escape(t)}</p>" for t in config.WARNING_LINES)
        rules = "".join(f"<li>{html.escape(t)}</li>" for t in config.RULE_LINES)
        st.markdown(
            f"<div class='t-sub'>{config.TITLE_SUB}</div>"
            f"<div class='t-main'>{config.TITLE_MAIN}</div>"
            f"<div class='t-mission'>{html.escape(config.INTRO_TEXT)}</div>"
            f"<div class='t-warn'><b>⚠️ 주의사항</b>{warn}</div>"
            f"<ul class='t-rules'>{rules}</ul>",
            unsafe_allow_html=True,
        )
        if st.button(config.START_BUTTON, use_container_width=True):
            st.session_state.screen = "play"
            st.rerun()
        st.markdown(f"<div class='t-foot'>{config.FOOTER_TEXT}</div>", unsafe_allow_html=True)


def is_rap_request(text):
    return "랩" in text and any(word in text for word in config.RAP_REQUEST_WORDS)


# 3. 게임 상태 초기화 (AI가 앞의 대화를 기억하도록 저장만 하고, 화면엔 마지막 한마디만 보여 준다)
if "game" not in st.session_state:
    reset_game()

# 처음 켰을 때는 시작 화면만 보여 주고, 게임 화면은 아예 그리지 않는다
if st.session_state.get("screen", "title") == "title":
    show_title()
    st.stop()

last = next(m for m in reversed(st.session_state.messages) if m["role"] == "assistant")

# 4. 맨 위: 목숨 + 호감도 (fx_slot 은 목숨 잃을 때 번쩍이는 효과 자리)
fx_slot = st.empty()
hud_slot = st.empty()
hud_slot.markdown(hud_html(), unsafe_allow_html=True)

# 5. 가운데: 표정 사진 + 말풍선
col_photo, col_bubble = st.columns([1.15, 1], gap="medium")
with col_photo:
    photo_slot = st.empty()
with col_bubble:
    bubble_slot = st.empty()

photo_slot.markdown(photo_html(last["emotion"]), unsafe_allow_html=True)
bubble_slot.markdown(bubble_html(last["content"]), unsafe_allow_html=True)

# 6. 아래: 입력 카드 (게임이 끝나면 결과 + 다시 하기 버튼)
prompt = None
with st.container(key="input_card"):
    if st.session_state.game == "play":
        prompt = st.chat_input(config.INPUT_PLACEHOLDER)
    else:
        end_text = config.CLEAR_TEXT if st.session_state.game == "clear" else config.GAME_OVER_TEXT
        st.markdown(f"<div class='end-banner'>{end_text}</div>", unsafe_allow_html=True)
        if st.button("처음부터 다시", use_container_width=True):
            reset_game()
            st.rerun()

# 7. 맨 아래: 회색 작은 설명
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


def say(emotion, pieces):
    """표정 바꾸고, 말풍선에 찍고, 기록에 남긴다."""
    photo_slot.markdown(photo_html(emotion), unsafe_allow_html=True)
    reply = type_out(pieces)
    st.session_state.messages.append({"role": "assistant", "content": reply, "emotion": emotion})
    return reply


def score(emotion, reply):
    """표정으로 호감도를 바꾸고, '맞짱깔'이 나오면 목숨을 하나 깎는다."""
    s = st.session_state
    change = config.AFFECTION_CHANGE.get(emotion, 0)
    s.affection = max(0, min(config.AFFECTION_MAX, s.affection + change))
    hit = config.LIFE_LOSS_WORD in reply.replace(" ", "")
    if hit:
        s.lives -= 1
        if s.lives <= 0:
            s.game = "over"
        fx_slot.markdown(HIT_FX, unsafe_allow_html=True)
    hud_slot.markdown(hud_html(breaking=hit), unsafe_allow_html=True)


def build_system_prompt(faces):
    a = st.session_state.affection
    mood = "아직 낯설어" if a < config.RAP_THRESHOLD / 2 else "좀 괜찮은 녀석 같아" if a < config.RAP_THRESHOLD else "꽤 마음에 들어"
    return "\n\n".join([
        config.SYSTEM_PROMPT.format(ambiguous=config.AMBIGUOUS_LINE),
        f"지금 이 팬에 대한 네 느낌: {mood}. 말투에 살짝만 티 내.",
        build_line_guide(lines.SITUATIONS),
        config.FACE_RULE.format(names=", ".join(faces)),
    ])


def end_if_finished():
    """게임이 끝났으면 잠깐 보여 준 뒤 결과 화면으로."""
    if st.session_state.game != "play":
        time.sleep(1.8)  # 목숨 잃는 애니메이션이 끝날 때까지 기다린다
        st.rerun()


# 8. 입력이 들어오면: 표정 먼저 바꾸고, 말풍선에 한 글자씩
if prompt:
    s = st.session_state
    api_key = get_api_key()

    # 8-1. 랩 부탁: 호감도가 모자라면 거절, 넘으면 즉석 랩
    if is_rap_request(prompt):
        s.messages.append({"role": "user", "content": prompt})
        if s.affection < config.RAP_THRESHOLD:
            reply = say(config.RAP_REFUSE_EMOTION, [config.RAP_REFUSE_LINE])
            score(config.RAP_REFUSE_EMOTION, reply)
        else:
            bubble_slot.markdown(bubble_html("…"), unsafe_allow_html=True)
            try:
                rap_prompt = config.SYSTEM_PROMPT.format(ambiguous=config.AMBIGUOUS_LINE) + "\n\n" + config.RAP_PROMPT
                chunks = stream_reply(api_key, config.MODEL, rap_prompt, s.messages)
                _, rest = split_emotion(chunks, [], config.RAP_OK_EMOTION)
                rap = "".join(rest).strip()[:80]
                if not rap or is_broken(rap):
                    rap = config.RAP_FALLBACK_LINE
            except Exception:
                rap = config.RAP_FALLBACK_LINE
            say(config.RAP_OK_EMOTION, [rap])
            s.game = "clear"
        end_if_finished()
        st.stop()

    # 8-2. 정해진 대답에 걸리면 AI 없이 바로 대답 (lines.py 의 FIXED_REPLIES)
    fixed = find_fixed_reply(prompt, lines.FIXED_REPLIES, s.fixed_counts)
    if fixed:
        emotion, line = fixed
        s.messages.append({"role": "user", "content": prompt})
        reply = say(emotion, [line])
        score(emotion, reply)
        end_if_finished()
        st.stop()

    # 8-3. 나머지는 AI가 상황별 대사 목록을 참고해서 대답
    if not api_key:
        bubble_slot.markdown(bubble_html("API 키가 설정 안 됐어."), unsafe_allow_html=True)
        st.stop()

    prev_emotion = last.get("emotion")
    s.messages.append({"role": "user", "content": prompt})
    bubble_slot.markdown(bubble_html("…"), unsafe_allow_html=True)

    faces = ai_faces()
    try:
        chunks = stream_reply(api_key, config.MODEL, build_system_prompt(faces), s.messages, lines.EXAMPLES)
        emotion, rest = split_emotion(chunks, faces, config.DEFAULT_EMOTION)

        # AI 대답을 끝까지 받아 놓고 검사한 다음 말풍선에 찍는다
        answer = "".join(rest).strip()

        # 영어로 거절하거나 'AI라서 못 해' 같은 말을 하면 치리치리 뱅뱅으로
        if is_broken(answer):
            emotion, answer = config.BROKEN_EMOTION, config.AMBIGUOUS_LINE

        # 설명을 늘어놓았으면 (너무 길면) 정해진 반응으로 바꾼다
        if len(answer) > config.MAX_REPLY_CHARS:
            emotion, answer = config.TOO_LONG_EMOTION, config.TOO_LONG_LINE

        # 화가 연속으로 나오면 다음 단계(맞짱)로: AI 대사 대신 정해진 대사
        step = lines.ESCALATIONS.get(emotion)
        if step and prev_emotion in (emotion, step["다음"]):
            emotion, answer = step["다음"], step["대사"]

        reply = say(emotion, [answer])
        score(emotion, reply)
    except Exception as e:
        s.messages.pop()  # 실패한 질문은 기록에서 뺀다
        bubble_slot.markdown(bubble_html("…뭔가 꼬였다. 다시 말해 봐."), unsafe_allow_html=True)
        st.toast(f"에러: {e}")
    end_if_finished()
