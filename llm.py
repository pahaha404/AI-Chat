# Groq API 호출
import re

from groq import Groq

# 답변 맨 앞의 [표정:기쁨] 태그를 찾는 패턴
FACE_TAG = re.compile(r"^\s*\[표정\s*[:：]\s*([^\]]+?)\s*\]\s*")


def stream_reply(api_key, model, system_prompt, messages):
    """AI 답변을 한 조각씩 돌려준다 (스트리밍)."""
    client = Groq(api_key=api_key)

    # 시스템 프롬프트 + 이전 대화 내역 결합
    # 지난 답변에도 표정 태그를 다시 붙여 줘야 AI가 형식을 계속 지킨다
    api_messages = [{"role": "system", "content": system_prompt}]
    for m in messages:
        content = m["content"]
        if m.get("emotion"):
            content = f"[표정:{m['emotion']}] {content}"
        api_messages.append({"role": m["role"], "content": content})

    stream = client.chat.completions.create(
        model=model,
        messages=api_messages,
        temperature=0.7,
        max_tokens=2048,
        stream=True,
    )

    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content


def split_emotion(chunks, emotions, default):
    """스트림 맨 앞의 표정 태그를 떼어 내고 (표정, 나머지 스트림)을 돌려준다."""
    buffer = ""
    for piece in chunks:
        buffer += piece
        head = buffer.lstrip()
        # 태그가 닫혔거나, 태그 없이 바로 답변이 시작됐으면 그만 모은다
        if "]" in buffer or (head and not head.startswith("[")) or len(buffer) > 40:
            break

    emotion = default
    match = FACE_TAG.match(buffer)
    if match:
        if match.group(1) in emotions:
            emotion = match.group(1)
        buffer = buffer[match.end():]

    def rest():
        if buffer:
            yield buffer
        yield from chunks

    return emotion, rest()
