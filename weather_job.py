"""매일 아침 8시: 오늘의 날씨 예보 → 카카오톡.

지역을 바꾸려면 LOCATION 줄만 고치면 됩니다.
"""
import common
from news_job import WEB_TOOLS

LOCATION = "서울"


def main():
    today = common.now_kst().strftime("%Y년 %m월 %d일 (%a)")
    prompt = f"""오늘은 {today}, 한국 시간 아침 8시입니다. 웹 검색으로 기상청·포털 날씨 등 최신 예보를 확인해
{LOCATION}의 오늘 날씨를 정리하세요.

아래 형식만 출력하고 다른 말은 쓰지 마세요(전체 180자 이내):
☀️ {LOCATION} 오늘 날씨
- 하늘: (맑음/흐림/비 등, 오전·오후 변화)
- 기온: 최저 ○도 / 최고 ○도
- 비·눈: (강수확률, 시간대)
- 미세먼지: (좋음/보통/나쁨)
- 한마디: (우산·옷차림 등 짧은 조언)
"""
    out = common.ask_claude(prompt, tools=WEB_TOOLS, effort="low")
    common.send_kakao([out[out.find("☀"):] if "☀" in out else out])
    common.log("날씨 카톡 전송 완료")


if __name__ == "__main__":
    main()
