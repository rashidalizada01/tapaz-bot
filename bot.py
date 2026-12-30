import asyncio
import os
import re
import sqlite3
import httpx
from bs4 import BeautifulSoup
from aiogram import Bot

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = int(os.environ["CHAT_ID"])
SEARCH_URL = os.environ["SEARCH_URL"]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
    "Accept-Encoding": "gzip, deflate",
}

def init_db():
    conn = sqlite3.connect("tapaz.db")
    conn.execute("CREATE TABLE IF NOT EXISTS seen_ads (ad_id TEXT PRIMARY KEY)")
    conn.commit()
    return conn

def parse_ads(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    ads = []
    for a in soup.select('a[href*="/elanlar/"]'):
        href = a.get("href", "")
        match = re.search(r"/(\d+)$", href)
        if not match:
            continue
        ad_id = match.group(1)
        text = " ".join(a.get_text(" ", strip=True).split())
        if "macbook" not in text.lower():
            continue
        price_match = re.search(r"(\d[\d\s]*)\s*AZN", text)
        if not price_match:
            continue
        price = int(price_match.group(1).replace(" ", ""))
        if 1000 <= price <= 2000:
            ads.append({
                "id": ad_id,
                "title": text,
                "price": price,
                "url": f"https://tap.az{href}" if href.startswith("/") else href,
            })
    return ads

async def monitor():
    bot = Bot(token=BOT_TOKEN)
    conn = init_db()
    first_run = conn.execute("SELECT COUNT(*) FROM seen_ads").fetchone()[0] == 0

    async with httpx.AsyncClient(headers=HEADERS, timeout=20, follow_redirects=True) as client:
        while True:
            try:
                resp = await client.get(SEARCH_URL)
                resp.raise_for_status()
                for ad in parse_ads(resp.text):
                    exists = conn.execute(
                        "SELECT 1 FROM seen_ads WHERE ad_id = ?", (ad["id"],)
                    ).fetchone()
                    if not exists:
                        conn.execute("INSERT INTO seen_ads (ad_id) VALUES (?)", (ad["id"],))
                        conn.commit()
                        if not first_run:
                            msg = f"💻 Yeni MacBook elanı:\n{ad['title']}\n🔗 {ad['url']}"
                            await bot.send_message(CHAT_ID, msg)
                first_run = False
            except Exception as e:
                print(f"Xəta: {e}")

            await asyncio.sleep(90)

if __name__ == "__main__":
    asyncio.run(monitor())
