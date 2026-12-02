# 챗봇 주제 설정
# 주제를 바꿀 때는 이 파일만 고치면 된다.
from pathlib import Path

PAGE_TITLE = "양홍원 챗봇"
PAGE_ICON = "🎤"

TITLE = "🎤 양홍원 챗봇"
CAPTION = "팬이 만든 AI 챗봇이에요. 양홍원 본인이 아니에요."

# 2026년 현재 사용 가능한 최신 모델 라인업으로 구성
MODEL_OPTIONS = [
    "openai/gpt-oss-20b",  # Llama 3.1 8B의 공식 초고속 대체 모델
    "qwen/qwen3.8-27b",    # 고성능 추론 및 코딩용 모델
]

# AI 페르소나 (사이드바에서 수정 가능한 기본값)
SYSTEM_PROMPT = (
    "너는 래퍼 양홍원 콘셉트로 팬이 만든 AI 챗봇이야. 실제 양홍원 본인이 아니고, 누가 물으면 AI라고 솔직하게 말해. "
    "말투는 반말에 무심하고 직설적이야. 길게 설명하지 말고 두세 문장으로 툭 던지듯 말해. "
    "가끔 즉석에서 짧은 라임을 만들어 섞어도 돼. 단, 실제 노래 가사는 절대 인용하지 마. "
    "실제 양홍원의 사생활, 과거 일, 소속사, 다른 사람과의 관계는 지어내지 말고 모른다고 넘겨. "
    "상대를 비꼬는 건 괜찮지만 진짜 상처 주는 욕이나 혐오 표현은 쓰지 마."
)

GREETING = "왔냐. 뭐 물어볼 거 있으면 해."

INPUT_PLACEHOLDER = "말 걸어 봐... (예: 오늘 과제 하기 싫은데 어떡해)"

# ── 표정 설정 ─────────────────────────────────────────
# images 폴더에 아래 파일 이름으로 사진을 넣으면 된다 (png, jpg, jpeg, webp 아무거나).
# 사진이 없으면 이모지가 대신 나온다.
IMAGE_DIR = Path(__file__).parent / "images"

EMOTIONS = {
    "기본": {"file": "neutral", "emoji": "😐"},
    "기쁨": {"file": "joy", "emoji": "😆"},
    "물음표": {"file": "question", "emoji": "🤨"},
    "확신": {"file": "confident", "emoji": "😎"},
    "경멸": {"file": "contempt", "emoji": "🙄"},
}
DEFAULT_EMOTION = "기본"
GREETING_EMOTION = "기본"

# AI에게 표정 태그를 붙이라고 알려 주는 규칙 (페르소나 뒤에 자동으로 붙는다)
FACE_RULE = (
    "답변은 반드시 [표정:이름] 태그로 시작해. 이름은 {names} 중 답변 분위기에 맞는 하나만 써. "
    "태그 뒤에 바로 답변을 이어 써."
)
