# Groq API 호출
import re

from groq import Groq

# 답변 맨 앞의 [표정:기쁨] 태그를 찾는 패턴
FACE_TAG = re.compile(r"^\s*\[표정\s*[:：]\s*([^\]]+?)\s*\]\s*")


def stream_reply(api_key, model, system_prompt, messages, examples=()):
    """AI 답변을 한 조각씩 돌려준다 (스트리밍)."""
    client = Groq(api_key=api_key)

    # 시스템 프롬프트 + 예시 대화 + 이전 대화 내역 결합
    # 지난 답변에도 표정 태그를 다시 붙여 줘야 AI가 형식을 계속 지킨다
    api_messages = [{"role": "system", "content": system_prompt}]
    for user_text, emotion, answer in examples:
        api_messages.append({"role": "user", "content": user_text})
        api_messages.append({"role": "assistant", "content": f"[표정:{emotion}] {answer}"})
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


def find_fixed_reply(text, rules, counts):
    """정해진 대답 규칙에 걸리면 (표정, 대사)를, 아니면 None을 돌려준다.
    counts 에 규칙별로 몇 번 걸렸는지 세서 다음 대사로 넘어간다."""
    for i, rule in enumerate(rules):
        checked = text
        for word in rule.get("제외", []):
            checked = checked.replace(word, "")
        if any(word in checked for word in rule["키워드"]):
            n = counts.get(i, 0)
            counts[i] = n + 1
            replies = rule["대사"]
            return rule["표정"], replies[min(n, len(replies) - 1)]
    return None


def build_line_guide(situations):
    """상황별 대사 목록을 AI에게 줄 설명문으로 바꾼다."""
    rows = []
    for s in situations:
        quotes = " / ".join(f'"{line}"' for line in s["대사"])
        row = f"- {s['상황']}: {quotes}"
        if s.get("포인트"):
            row += f" (포인트: {s['포인트']})"
        rows.append(row)
    return (
        "아래는 상황별 대사 목록이야. 대화가 그 상황이면 대사를 그대로 쓰거나 살짝 바꿔 써. "
        "매 답변을 대사로만 채우지 말고, 평소엔 이 대사들 말투로 자연스럽게 말해.\n" + "\n".join(rows)
    )
