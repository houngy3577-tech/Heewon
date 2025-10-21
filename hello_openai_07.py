import os, re, time, unicodedata
from typing import List, Optional  
from openai import OpenAI
from pydantic import BaseModel


OPENAI_API_KEY = "..."

client = OpenAI(api_key=OPENAI_API_KEY)

class QuizPair(BaseModel):
    discription: str
    answer: str


def _normalize_text(s: str) -> str:
    return unicodedata.normalize("NFKC", (s or "").strip().lower())

def _is_single_word(s: str) -> bool:
    return bool(s) and not bool(re.search(r"\s", s))  

def _answer_leaks_in_question(question: str, answer: str) -> bool:
    q = _normalize_text(question)
    a = _normalize_text(answer)
    return bool(a) and a in q 

def make_quiz(주제: str, 난이도: str, 이전_문항들: Optional[List[str]] = None) -> tuple[str, str]:
    """
    '용어 설명 → 무엇일까요?' 형식의 단답형(한 단어) 퀴즈 1개 생성.
    문제문 내 정답 유출 금지, 중복 문항 회피.
    """
    이전_블록 = ""
    if 이전_문항들:
        최근 = 이전_문항들[-3:]
        if 최근:
            이전_블록 = "다음과 같은 이전 문제와 겹치지 않게 출제하세요:\n" + "\n".join(f"- {q}" for q in 최근)

    prompt = f"""
당신은 야구 해설위원 출신의 퀴즈 출제자입니다.
한국 프로야구(KBO) 관련 **용어**를 골라, 그 용어의 **정의/특징을 설명한 뒤 '무엇일까요?'로 끝나는** 단일 문항을 만들어 주세요.
문제 형식은 반드시 “해당 용어를 설명하면 답을 맞추는 형식”이어야 합니다.

- 주제: {주제}
- 난이도: {난이도}
- 난이도 '쉬움'은 입문자도 맞출 수 있는 기본 용어/개념 위주
- 난이도 '어려움'은 1년 이상 팬 수준의 심화 용어/규정 위주
- {이전_블록}

🎯 필수 조건
1) 문제의 **정답은 반드시 '한 단어'** 로만 작성 (공백/조사/부연 금지)
2) **문제문(discription)에 정답 텍스트가 포함되면 안 됨**
3) 문제는 **한 문장**이며, 끝에 반드시 **"(단답형)"** 를 포함
4) 질문은 **"…무엇일까요? (단답형)"** 로 마무리
5) JSON 외 다른 문장 출력 금지

❌ 금지:
- "한국 프로야구에서 '안타'는 무엇인가요?" 같은 직접 정의 질문

✅ 예시(설명 → 무엇일까요?):
- "타자가 친 공이 수비가 처리하기 전에 안전하게 1루에 도달하는 이 기록을 무엇일까요? (단답형)" → 정답: "안타"
- "투수가 규정에 어긋나는 동작으로 주자를 기만하거나 투구 동작을 중단할 때 선언되는 판정을 무엇일까요? (단답형)" → 정답: "보크"

🧩 출력(JSON만):
{{
  "discription": "용어를 설명하는 한 문장 + '무엇일까요? (단답형)'",
  "answer": "정답(한 단어)"
}}
"""

    for _ in range(3):
        resp = client.responses.parse(
            model="gpt-4o-mini",
            input=prompt,
            text_format=QuizPair,
        )
        설명 = resp.output_parsed.discription
        답변 = resp.output_parsed.answer

        if not _is_single_word(답변):
            time.sleep(0.2); continue
        if _answer_leaks_in_question(설명, 답변):
            time.sleep(0.2); continue
        if "(단답형)" not in 설명:
            설명 = 설명.rstrip(" ?") + " (단답형)"

        return 설명, 답변

    return "투수가 규정에 어긋나는 동작으로 주자를 기만할 때 선언되는 판정을 무엇일까요? (단답형)", "보크"

def normalize(txt: str) -> str:
    return _normalize_text(txt)

print("<KBO 상식 퀴즈 맞추기>")
print("정답을 맞추면 스트라이크, 틀리면 볼입니다.")
print("정답을 다 맞춰서 삼진아웃을 잡아보세요!")
난이도 = input("난이도를 선택하세요(쉬움/어려움): ")

if 난이도 not in ["쉬움", "어려움"]:
    print("잘못된 입력입니다. 기본값 '쉬움'으로 설정합니다.")
    난이도 = "쉬움"

최대_문제수 = 6
필요_정답수 = 3
허용_오답수 = 4

정답수 = 0
오답수 = 0
출제수 = 0
이전_문항들: List[str] = []  

while 출제수 < 최대_문제수:
    출제수 += 1

    퀴즈_설명, 퀴즈_답변 = make_quiz("한국 프로야구 상식·용어·규칙", 난이도, 이전_문항들)

    print(f"{출제수}: {퀴즈_설명}")
    이전_문항들.append(퀴즈_설명)

    유저가_입력한_답변 = input("당신의 답은? ")

    if normalize(퀴즈_답변) == normalize(유저가_입력한_답변):
        정답수 += 1
        print("스트라이크! 정답입니다")
    else:
        오답수 += 1
        print("볼! 정답은", 퀴즈_답변, "입니다.")

    if 정답수 >= 필요_정답수:
        print("\n축하합니다. 삼진 아웃!")
        break
    if 오답수 >= 허용_오답수:
        print("\n아쉽습니다. 볼넷!")
        break

if 출제수 == 최대_문제수 and 정답수 < 필요_정답수 and 오답수 < 허용_오답수:
    print(f"\n퀴즈 종료! 총 {출제수}문제 / 정답 {정답수} / 오답 {오답수}")
