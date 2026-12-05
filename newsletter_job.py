"""5분마다: Gmail '뉴스레터' 라벨 새 메일 → Claude 5줄 요약 → 카카오톡."""
import json
from email.utils import parseaddr

import common

LABEL = "뉴스레터"
DONE_FILE = common.STATE / "newsletter_done.json"

PROMPT = """아래는 뉴스레터 이메일 본문입니다. 핵심 내용 5가지를 한국어로 요약하세요.
규칙:
- 정확히 아래 형식만 출력하고 다른 말은 쓰지 마세요.
1. [짧은 제목] 핵심 한두 문장
2. ...
3. ...
4. ...
5. ...
- 각 항목 120자 이내. 숫자·지표·종목명 등 구체 정보는 살리세요.
- 광고, 구독/수신거부 안내, 채용공고, 이벤트 홍보는 제외하세요.
- 투자 권유나 개인 의견을 덧붙이지 말고 메일 내용만 요약하세요.
- 내용이 5가지가 안 되면 있는 만큼만 쓰세요.
"""


def main():
    first_run = not DONE_FILE.exists()
    done = set(json.loads(DONE_FILE.read_text(encoding="utf-8"))) if not first_run else set()

    conn = common.gmail_connect()
    new = []
    for uid in common.gmail_search(conn, f"label:{LABEL} newer_than:2d"):
        gid = common.gmail_msgid(conn, uid)
        if gid not in done:
            new.append((uid, gid))

    if first_run:
        done.update(g for _, g in new)
        common.log(f"초기화: 기존 뉴스레터 {len(new)}통 건너뜀")
        new = []

    for uid, gid in new:
        msg = common.gmail_fetch(conn, uid)
        subject = common.decode(msg.get("Subject"))
        name, addr = parseaddr(common.decode(msg.get("From")))
        sender = name or addr
        common.log(f"새 뉴스레터: {sender} | {subject}")
        summary = common.ask_claude(PROMPT + f"\n제목: {subject}\n\n본문:\n" + common.body_text(msg))
        common.send_kakao([f"📰 [{sender}] 뉴스레터 요약\n{subject}\n\n{summary}"])
        done.add(gid)
        DONE_FILE.write_text(json.dumps(sorted(done)[-2000:]), encoding="utf-8")
        common.log("카톡 전송 완료")

    conn.logout()
    DONE_FILE.write_text(json.dumps(sorted(done)[-2000:]), encoding="utf-8")


if __name__ == "__main__":
    main()
