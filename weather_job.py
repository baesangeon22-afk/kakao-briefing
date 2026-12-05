"""매일 아침 8시: 오늘의 날씨 예보 → 카카오톡.

지역을 바꾸려면 LOCATION 줄만 고치면 됩니다.
"""
from datetime import date

import common

LOCATION = "서울"

# Claude 구독 토큰(CLAUDE_CODE_OAUTH_TOKEN) 발급일: 2026-12-05, 유효기간 1년
TOKEN_EXPIRES = date(2027, 12, 5)
REMIND_DAYS = {60, 30, 14, 7, 3, 2, 1, 0}


def expiry_notice():
    left = (TOKEN_EXPIRES - common.now_kst().date()).days
    if left in REMIND_DAYS or left < 0:
        when = "오늘" if left == 0 else (f"{-left}일 지남" if left < 0 else f"D-{left}")
        return (f"🔑 Claude 토큰 만료 알림 ({when}, 만료일 {TOKEN_EXPIRES:%Y-%m-%d})\n"
                "PC에서 Claude에게 '카톡 브리핑 토큰 재발급해줘'라고 말하면 됩니다.")
    return None


def main():
    notice = expiry_notice()
    if notice:  # 토큰이 만료돼도 알림은 가도록 Claude 호출 전에 먼저 보냄
        common.send_kakao([notice])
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
    out = common.ask_claude(prompt, web=True)
    common.send_kakao([out[out.find("☀"):] if "☀" in out else out], link="https://weather.naver.com")
    common.log("날씨 카톡 전송 완료")


if __name__ == "__main__":
    main()
