"""클라우드(GitHub Actions)용 공통 기능: 카카오톡 전송, Claude 호출, Gmail 읽기.

필요한 GitHub Secrets:
  ANTHROPIC_API_KEY, KAKAO_REST_KEY, KAKAO_CLIENT_SECRET, TOKEN_KEY,
  GMAIL_USER, GMAIL_APP_PASSWORD
카카오 토큰은 TOKEN_KEY로 암호화해 state/kakao_tokens.enc 에 저장합니다(갱신 시 자동 커밋).
"""
import email
import email.header
import html
import imaplib
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import anthropic
import requests
from cryptography.fernet import Fernet

BASE = Path(__file__).resolve().parent
STATE = BASE / "state"
STATE.mkdir(exist_ok=True)
TOKENS_ENC = STATE / "kakao_tokens.enc"
KST = timezone(timedelta(hours=9))
MODEL = "claude-opus-5-5"
LIMIT = 200  # 카카오 텍스트 메시지 1건 최대 글자 수


for _k in ("ANTHROPIC_API_KEY", "KAKAO_REST_KEY", "KAKAO_CLIENT_SECRET", "TOKEN_KEY", "GMAIL_USER", "GMAIL_APP_PASSWORD"):
    if _k in os.environ:  # 복사 과정에서 섞인 BOM·공백 제거
        os.environ[_k] = re.sub(r"[﻿\s]", "", os.environ[_k])


def now_kst():
    return datetime.now(KST)


def log(msg):
    print(f"[{now_kst():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)


# ---------------- 카카오톡 ----------------
def _fernet():
    return Fernet(os.environ["TOKEN_KEY"].encode())


def load_tokens():
    return json.loads(_fernet().decrypt(TOKENS_ENC.read_bytes()))


def save_tokens(tokens):
    TOKENS_ENC.write_bytes(_fernet().encrypt(json.dumps(tokens).encode()))


def refresh_tokens():
    tokens = load_tokens()
    r = requests.post("https://kauth.kakao.com/oauth/token", data={
        "grant_type": "refresh_token",
        "client_id": os.environ["KAKAO_REST_KEY"],
        "client_secret": os.environ["KAKAO_CLIENT_SECRET"],
        "refresh_token": tokens["refresh_token"],
    }, timeout=20)
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"카카오 토큰 갱신 실패(재로그인 필요): {data}")
    rotated = "refresh_token" in data
    tokens.update(data)
    if rotated:  # 리프레시 토큰이 새로 발급된 경우에만 파일이 바뀜 → 커밋됨
        save_tokens(tokens)
        log("카카오 리프레시 토큰 갱신됨")
    return tokens


def chunk(text):
    parts, cur = [], ""
    for line in text.splitlines():
        while len(line) > LIMIT:
            if cur:
                parts.append(cur)
                cur = ""
            parts.append(line[:LIMIT])
            line = line[LIMIT:]
        cand = f"{cur}\n{line}" if cur else line
        if len(cand) > LIMIT:
            parts.append(cur)
            cur = line
        else:
            cur = cand
    if cur.strip():
        parts.append(cur)
    return [p for p in parts if p.strip()]


def send_kakao(blocks):
    """blocks: 문자열 목록. 블록마다 별도 메시지(200자 넘으면 나눠 보냄)."""
    tokens = refresh_tokens()
    for block in blocks:
        for part in chunk(block):
            template = {
                "object_type": "text",
                "text": part,
                "link": {"web_url": "https://mail.google.com", "mobile_web_url": "https://mail.google.com"},
            }
            r = requests.post(
                "https://kapi.kakao.com/v2/api/talk/memo/default/send",
                headers={"Authorization": f"Bearer {tokens['access_token']}"},
                data={"template_object": json.dumps(template, ensure_ascii=False)},
                timeout=20,
            )
            if r.status_code != 200:
                raise RuntimeError(f"카톡 전송 실패: {r.status_code} {r.text}")
            time.sleep(0.5)


# ---------------- Claude ----------------
_client = None


def ask_claude(prompt, tools=None, effort="low", max_tokens=16000):
    """Claude에게 묻고 최종 텍스트를 돌려줌. 웹검색 같은 서버 도구의 pause_turn 도 처리."""
    global _client
    if _client is None:
        _client = anthropic.Anthropic(max_retries=4)
    messages = [{"role": "user", "content": prompt}]
    kwargs = dict(
        model=MODEL,
        max_tokens=max_tokens,
        output_config={"effort": effort},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if tools:
        kwargs["tools"] = tools
    for _ in range(8):
        resp = _client.beta.messages.create(messages=messages, **kwargs)
        if resp.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": resp.content})
            continue
        if resp.stop_reason == "refusal":
            raise RuntimeError(f"Claude가 요청을 거절함: {resp.stop_details}")
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        if not text:
            raise RuntimeError(f"Claude 응답이 비어 있음(stop_reason={resp.stop_reason})")
        return text
    raise RuntimeError("Claude 응답이 너무 여러 번 중단됨")


# ---------------- Gmail ----------------
def decode(s):
    out = []
    for text, enc in email.header.decode_header(s or ""):
        out.append(text.decode(enc or "utf-8", errors="replace") if isinstance(text, bytes) else text)
    return "".join(out).strip()


def body_text(msg):
    plain, htm = None, None
    for part in msg.walk():
        if part.get_content_disposition() == "attachment":
            continue
        ctype = part.get_content_type()
        if ctype in ("text/plain", "text/html"):
            payload = part.get_payload(decode=True) or b""
            text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
            if ctype == "text/plain" and plain is None:
                plain = text
            elif ctype == "text/html" and htm is None:
                htm = text
    if htm and (not plain or len(plain) < 200):
        t = re.sub(r"(?is)<(script|style).*?</\1>", " ", htm)
        t = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", t)
        t = re.sub(r"<[^>]+>", " ", t)
        plain = html.unescape(t)
    plain = re.sub(r"https?://\S+", "", plain or "")
    plain = re.sub(r"[ \t |]+", " ", plain)
    plain = re.sub(r"\n\s*\n+", "\n", plain)
    return plain.strip()


def gmail_connect():
    conn = imaplib.IMAP4_SSL("imap.gmail.com")
    conn.login(os.environ["GMAIL_USER"], os.environ["GMAIL_APP_PASSWORD"].replace(" ", ""))
    box = "INBOX"
    for b in conn.list()[1]:
        line = b.decode(errors="replace")
        if "\\All" in line:
            box = line.split(' "/" ')[-1]
    conn.select(box, readonly=True)
    return conn


def gmail_search(conn, query):
    conn.literal = query.encode("utf-8")
    _, data = conn.uid("SEARCH", "CHARSET", "UTF-8", "X-GM-RAW")
    return data[0].split() if data and data[0] else []


def gmail_msgid(conn, uid):
    _, meta = conn.uid("FETCH", uid, "(X-GM-MSGID)")
    raw = meta[0] if isinstance(meta[0], bytes) else meta[0][0]
    m = re.search(rb"X-GM-MSGID (\d+)", raw)
    return m.group(1).decode() if m else uid.decode()


def gmail_fetch(conn, uid):
    _, raw = conn.uid("FETCH", uid, "(BODY.PEEK[])")
    return email.message_from_bytes(raw[0][1])
