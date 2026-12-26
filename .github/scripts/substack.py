"""Puts the three newest Substack posts on the home page.
Changes index.html only if the feed is readable and has something newer. On any problem the old posts stay."""
import datetime, email.utils, html, os, re, sys, time, urllib.request, zoneinfo
import xml.etree.ElementTree as ET

FEED = "https://aliciabankhofer.substack.com/feed"
VIENNA = zoneinfo.ZoneInfo("Europe/Vienna")
BLOCK = re.compile(r'(<span class="en">New on Substack</span></h2>\s*<ul class="list">)(.*?)(</ul>)', re.S)
LINK = re.compile(r"https://aliciabankhofer\.substack\.com/p/[A-Za-z0-9_-]+")


def read_feed():
    if os.environ.get("FEED_FILE"):
        return open(os.environ["FEED_FILE"], "rb").read()
    for attempt in range(3):
        try:
            req = urllib.request.Request(FEED, headers={
                "User-Agent": "bankhoferedu.com feed reader (+https://bankhoferedu.com)",
                "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8"})
            return urllib.request.urlopen(req, timeout=30).read()
        except Exception as e:
            reason = f"{type(e).__name__}: {e}"
            print(f"Attempt {attempt + 1}: {reason}")
            if attempt < 2:
                time.sleep(15)
    print(f"::error::Substack could not be read ({reason}). The old posts stay on the home page.")
    sys.exit(1)


def posts(xml):
    out = []
    for item in ET.fromstring(xml).iter("item"):
        title = " ".join((item.findtext("title") or "").split())
        title = re.sub(r"\s+[-\u2013\u2014]\s+", ". ", title)  # no dashes in the site's texts
        link = (item.findtext("link") or "").split("?")[0].strip()
        when = item.findtext("pubDate")
        if title and when and LINK.fullmatch(link):
            out.append((email.utils.parsedate_to_datetime(when).astimezone(VIENNA), title, link))
    return sorted(out, reverse=True)[:3]


def main(path):
    page = open(path, encoding="utf-8").read()
    found = BLOCK.search(page)
    if not found:
        sys.exit("The Substack list was not found in " + path)
    try:
        new = posts(read_feed())
    except ET.ParseError:
        sys.exit("Substack did not send a feed. Nothing changed.")
    if len(new) < 3:
        sys.exit("Fewer than three posts in the feed. Nothing changed.")
    shown = [datetime.datetime.strptime(d, "%d.%m.%Y").date() for d in re.findall(r'class="tag">([\d.]+)<', found[2])]
    if shown and new[0][0].date() < max(shown):
        sys.exit("The feed is older than the home page. Nothing changed.")
    items = "".join(
        f'<li><span class="tag">{d:%d.%m.%Y}</span><a lang="en" href="{u}" target="_blank" rel="noopener">'
        f'{html.escape(t, quote=False)}</a></li>' for d, t, u in new)
    if items == found[2]:
        print("No new posts.")
        return
    page = page[:found.start(2)] + items + page[found.end(2):]
    now = datetime.datetime.now(VIENNA)
    page = re.sub(r"(Zuletzt aktualisiert: )\d\d\.\d\d\.\d{4}", lambda m: m[1] + f"{now:%d.%m.%Y}", page)
    page = re.sub(r"(Last updated: )\d{1,2} [A-Z][a-z]+ \d{4}", lambda m: m[1] + f"{now.day} {now:%B %Y}", page)
    open(path, "w", encoding="utf-8").write(page)
    print("Updated:", *(t for _, t, _ in new), sep="\n  ")


if __name__ == "__main__":
    main(sys.argv[1])
