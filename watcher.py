import os, re, sys, requests
from playwright.sync_api import sync_playwright

URL = os.environ["TARGET_URL"]
TOPIC = os.environ["NTFY_TOPIC"]
DEBUG = os.environ.get("DEBUG") == "1"
WINDOW = int(os.environ.get("WINDOW") or 300)

def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s.lower())).strip()

def aliases(name, default=""):
    raw = os.environ.get(name) or default
    return [norm(x) for x in raw.split(",") if norm(x)]

TEAM_A = aliases("TEAM_A", "india,ind,bharat")
TEAM_B = aliases("TEAM_B", "sri lanka,srilanka,sl")
MATCH_NO = aliases("MATCH_NO", "2nd odi,second odi,odi 2,2nd one day,odi no 2")
BUY = aliases("BUY_WORDS", "book now,buy tickets,buy ticket,buy now,book tickets,book ticket")

def find_all(text, words):
    if not words:
        return []
    pat = r"\b(?:" + "|".join(re.escape(w) for w in words) + r")\b"
    return list(re.finditer(pat, text))

def get_page_text(url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(
            user_agent="Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36",
            locale="en-IN",
        )
        page = ctx.new_page()
        page.goto(url, wait_until="networkidle", timeout=45000)
        for _ in range(4):
            page.mouse.wheel(0, 2500)
            page.wait_for_timeout(800)
        text = page.inner_text("body")
        browser.close()
        return norm(text)

def tickets_released(text):
    for a in find_all(text, TEAM_A):
        win = text[max(0, a.start() - WINDOW): a.end() + WINDOW]
        if not find_all(win, TEAM_B):
            continue
        if MATCH_NO and not find_all(win, MATCH_NO):
            continue
        if not find_all(win, BUY):
            continue
        return win
    return None

def notify(snippet):
    requests.post(
        f"https://ntfy.sh/{TOPIC}",
        data=f"Booking looks open. Matched text: ...{snippet[:200]}...".encode("utf-8"),
        headers={
            "Title": "IND vs SL tickets are LIVE",
            "Priority": "urgent",
            "Tags": "cricket,tickets",
            "Click": URL,
        },
        timeout=15,
    )

def main():
    try:
        text = get_page_text(URL)
    except Exception as e:
        print("fetch failed:", e)
        sys.exit(0)
    print("page text length:", len(text))
    print("aliases:", TEAM_A, TEAM_B, MATCH_NO, BUY)
    if DEBUG:
        print(text[:3000])
    hit = tickets_released(text)
    if hit:
        notify(hit)
        print("RELEASED:", hit)
        open("released.flag", "w").write("1")

if __name__ == "__main__":
    main()
