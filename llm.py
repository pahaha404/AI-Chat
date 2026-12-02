# Groq API 호출
from groq import Groq


def stream_reply(api_key, model, system_prompt, messages):
    """AI 답변을 한 조각씩 돌려준다 (스트리밍)."""
    client = Groq(api_key=api_key)

    # 시스템 프롬프트 + 이전 대화 내역 결합
    api_messages = [{"role": "system", "content": system_prompt}]
    for m in messages:
        api_messages.append({"role": m["role"], "content": m["content"]})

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
