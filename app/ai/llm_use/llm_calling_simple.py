import os
from anthropic import Anthropic
from .classification_list import TOOLS

client = Anthropic(api_key=os.getenv("CLAUDE_STUDY_API_KEY"))

# Claude tool 형식: OpenAI function calling 형식(TOOLS)을 {name, description, input_schema}로 변환
CLAUDE_TOOLS = [
    {
        "name": t["function"]["name"],
        "description": t["function"]["description"],
        "input_schema": t["function"]["parameters"],
    }
    for t in TOOLS
]

def generate_response(user_message: str) -> str:
    response = client.messages.create(
        model="claude-haiku-5-5",
        # Claude는 system 프롬프트를 messages가 아닌 system 파라미터로 전달
        system="데이터베이스 조회가 필요하지 않은 일반적인 대화에 자연스럽게 응답하세요.답변은 간결하게 1-3문장 이내로 유지하세요.",
        messages=[
            {
                "role": "user",
                "content": user_message,
            },
        ],
        # Claude는 max_tokens 필수
        max_tokens=500,
    )
    # content 첫 블록이 thinking일 수 있어 text 블록만 모은다
    return "".join(block.text for block in response.content if block.type == "text").strip()


def classify_message(message: str) -> str:
    response = client.messages.create(
        # temperature는 분류 작업에 맞는 낮은 값으로 설정. 기본값은 1
        model="claude-haiku-5-5",
        messages=[
            # {"role": "system","content": "사용자의 질문을 분석하여 가장 적절한 tool을 선택하세요."},
            {"role": "user", "content": message}
        ],
        tools=CLAUDE_TOOLS,
        tool_choice={"type": "auto"},
        max_tokens=200,
        )
    tool_calls = [block for block in response.content if block.type == "tool_use"]
    if not tool_calls:
        return "답변이 어려운 질문입니다."
    return tool_calls[0].name


# def classify_message(message: str) -> str:
#     response = client.chat.completions.create(
#         model="gpt-4.1-mini",
#         messages=[
#             {
#                 "role": "system",
#                 "content": """
#                     사용자의 질문을 아래 3가지 중 하나로 분류하세요.
#                     get_my_orders:
#                     로그인한 사용자 본인의 주문 내역을 조회하는 질문
#                     get_my_profile:
#                     사용자 본인의 회원정보를 조회하는 질문
#                     get_policy:
#                     환불, 교환, 배송 등 사내정책에 대한 질문

#                     질문이 위 3가지 중 하나에 해당하면 해당 카테고리의 이름만 출력하세요.
#                     해당하지 않으면 "답변이 어려운 질문입니다."라고 출력하세요.

#                     반드시 분류 결과만 출력하고, 설명이나 다른 문장은 출력하지 마세요.
#                     """,
#             },
#             {
#                 "role": "user",
#                 "content": message,
#             },
#         ],
#         temperature=0,
#     )

#     return response.choices[0].message.content.strip()
