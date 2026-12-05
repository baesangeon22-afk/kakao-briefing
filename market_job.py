"""오늘의 지수(경제지표) → 카카오톡. 매일 9시·12시·16시(KST).

숫자는 Claude가 아니라 시세 데이터(Yahoo Finance)에서 바로 가져와 정확하고, 구독 사용량도 쓰지 않습니다.
항목을 바꾸려면 ITEMS 목록만 고치면 됩니다.
"""
import requests

import common

# (표시 이름, 시세 코드, 표시 방식)
ITEMS = [
    ("코스피", "^KS11", "idx"),
    ("코스닥", "^KQ11", "idx"),
    ("원·달러", "KRW=X", "krw"),
    ("엔(100엔)", "JPYKRW=X", "jpy"),
    ("나스닥", "^IXIC", "idx"),
    ("S&P500", "^GSPC", "idx"),
    ("다우", "^DJI", "idx"),
    ("WTI", "CL=F", "usd"),
    ("금", "GC=F", "usd"),
    ("비트코인", "BTC-KRW", "btc"),
]
LINK = "https://finance.naver.com"


def quote(symbol):
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
                     params={"range": "5d", "interval": "1d"},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    res = r.json()["chart"]["result"][0]
    closes = [c for c in res["indicators"]["quote"][0]["close"] if c is not None]
    last = res["meta"].get("regularMarketPrice") or closes[-1]
    prev = closes[-2] if len(closes) >= 2 else None
    return last, prev


def fmt(kind, last, prev):
    if kind == "krw":
        val = f"{last:,.1f}원"
    elif kind == "jpy":
        val = f"{last * 100:,.1f}원"
    elif kind == "usd":
        val = f"{last:,.2f}달러"
    elif kind == "btc":
        val = f"{last / 10000:,.0f}만원"
    else:
        val = f"{last:,.2f}"
    if prev:
        pct = (last - prev) / prev * 100
        arrow = "▲" if pct > 0 else ("▼" if pct < 0 else "-")
        val += f" ({arrow}{abs(pct):.2f}%)"
    return val


def build_block():
    lines = [f"📈 오늘의 지수 ({common.now_kst():%m/%d %H:%M})"]
    for name, sym, kind in ITEMS:
        try:
            lines.append(f"{name} {fmt(kind, *quote(sym))}")
        except Exception as e:
            common.log(f"{name} 시세 실패: {e}")
            lines.append(f"{name} 확인불가")
    lines.append("※ 국내는 현재가, 미국은 직전 거래일 마감 기준")
    return "\n".join(lines)


def main():
    block = build_block()
    common.log("\n" + block)
    common.send_kakao([block], link=LINK)
    common.log("지수 카톡 전송 완료")


if __name__ == "__main__":
    main()
