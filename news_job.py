"""매일 오후 4시: 오늘의 주요 뉴스(카테고리별 5개, 경제·정치 제외) → 카카오톡.

카테고리를 바꾸려면 CATEGORIES 줄만 고치면 됩니다.
"""
import common

CATEGORIES = ["사회", "국제", "연예", "스포츠", "IT·과학", "생활·문화"]

WEB_TOOLS = [
    {
        "type": "web_search_20260209",
        "name": "web_search",
        "max_uses": 15,
        "user_location": {"type": "approximate", "country": "KR", "timezone": "Asia/Seoul"},
    },
]


def build_prompt():
    today = common.now_kst().strftime("%Y년 %m월 %d일")
    return f"""오늘은 {today}(한국 시간)입니다. 웹 검색으로 오늘(최근 24시간) 한국에서 화제가 된 뉴스를 찾아
카테고리별 주요 뉴스 5개씩 골라 정리하세요.

카테고리: {", ".join(CATEGORIES)}

제외할 것(절대 넣지 말 것):
- 경제 뉴스 전반: 주식·증시·코인·환율·금리·부동산·집값·기업 실적
- 정치·정부 정책·선거·국회 관련 뉴스
- 광고성 기사, 확인되지 않은 루머

작성 규칙:
- 아래 형식만 출력하고, 인사말·설명·출처 목록 등 다른 말은 쓰지 마세요.
- 카테고리 사이에는 빈 줄 하나.
- 각 항목은 35자 이내의 짧은 한 줄(무슨 일이 있었는지 핵심만).
- 같은 사건을 중복해서 넣지 마세요. 반드시 오늘 소식 위주로.

형식:
【사회】
1. ...
2. ...
3. ...
4. ...
5. ...

【국제】
1. ...
(이하 모든 카테고리 같은 형식)
"""


def main():
    common.log("뉴스 브리핑 시작")
    out = common.ask_claude(build_prompt(), tools=WEB_TOOLS, effort="medium")
    if "【" not in out:
        raise RuntimeError(f"형식이 맞지 않는 응답: {out[:300]}")
    out = out[out.index("【"):]
    header = f"🗞 오늘의 주요 뉴스 ({common.now_kst():%m/%d})"
    blocks = [header] + [b.strip() for b in out.split("\n\n") if b.strip()]
    common.send_kakao(blocks)
    common.log("뉴스 브리핑 카톡 전송 완료")


if __name__ == "__main__":
    main()
