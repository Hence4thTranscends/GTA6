"""Collect recent GTA VI coverage without modifying reviewed site content."""
import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

feeds = {
    "Take-Two": "https://ir.take2games.com/rss/news-releases.xml",
    "RockstarINTEL": "https://rockstarintel.com/feed/",
    "VGC": "https://www.videogameschronicle.com/feed/",
    "GamesRadar+": "https://www.gamesradar.com/feeds.xml",
    "Gematsu": "https://www.gematsu.com/feed",
    "Push Square": "https://www.pushsquare.com/feeds/latest",
    "Pure Xbox": "https://www.purexbox.com/feeds/latest",
    "GTA Base": "https://www.gtabase.com/news/feed/rss/",
}
target = Path("data/news.json")
reviewed = Path("index.html").read_text()
now = datetime.now(timezone.utc)
cutoff = max(now - timedelta(days=14), datetime(2027, 1, 2, tzinfo=timezone.utc))


def parse(item, source):
    title = " ".join(html.unescape(item.findtext("title", "")).split())
    if not re.search(r"\b(?:gta|grand theft auto)\s*(?:vi|6)\b", title, re.I):
        return
    if len(title) > 240 or re.search(
        r"\b(rumou?rs?|leaks?|leaked|allegedly|spoilers?|speculation|"
        r"wish ?list|cheats?|walkthrough|giveaway|download|how to|guide|"
        r"unconfirmed|might|could|predict\w*|unofficial|sponsored)\b|[?<>]", title, re.I
    ):
        return
    link = urlsplit(item.findtext("link", "").strip())
    if link.scheme != "https" or link.netloc.removeprefix("www.") != urlsplit(feeds[source]).hostname.removeprefix("www."):
        return
    url = link._replace(query="", fragment="").geturl()
    if not link.path.strip("/") or url in reviewed:
        return
    date = parsedate_to_datetime(item.findtext("pubDate", "")).astimezone(timezone.utc)
    if cutoff <= date <= now:
        return dict(date=date.date().isoformat(), source=source, title=title, url=url)


def main():
    rows = json.loads(target.read_text()) if target.exists() else []
    seen = {entry[key].casefold() for entry in rows for key in ("url", "title")}
    healthy = 0
    for name, feed in feeds.items():
        try:
            with urlopen(Request(feed, headers={"User-Agent": "Everything-GTA-VI/1.0 RSS reader"}), timeout=15) as response:
                xml = response.read(5000000)
            if b"<!ENTITY" in xml.upper():
                raise ValueError("unexpected entity declaration")
            items = ET.fromstring(xml).findall("./channel/item")
            if not items:
                raise ValueError("empty feed")
            healthy += 1
            print(name, len(items), "items")
            for item in items:
                try:
                    row = parse(item, name)
                except (TypeError, ValueError, OverflowError):
                    continue
                if row:
                    keys = {row["url"].casefold(), row["title"].casefold()}
                    if seen.isdisjoint(keys):
                        rows.append(row)
                        seen.update(keys)
        except Exception as exc:
            print(f"::warning::{name} unavailable ({type(exc).__name__})")
    if not healthy:
        raise SystemExit("No usable news sources")
    rows = sorted((r for r in rows if r["url"] not in reviewed),
                  key=lambda r: r["date"], reverse=True)[:50]
    target.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    print(healthy, "feeds available,", len(rows), "links saved")


if __name__ == "__main__":
    main()
