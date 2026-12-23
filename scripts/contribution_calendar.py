"""Render the public GitHub contribution calendar as self-contained SVGs."""
import datetime as dt
import html
import re
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

USERNAME = "jorgesm03047-code"

class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.tips = {}
        self.active = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "td" and a.get("data-date") and a.get("data-level") is not None:
            date = dt.date.fromisoformat(a["data-date"])
            self.cells[date] = (int(a["data-level"]), a.get("id"), a.get("data-count"))
        elif tag == "tool-tip" and a.get("for"):
            self.active = a["for"]
            self.parts = []

    def handle_data(self, data):
        if self.active is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.active is not None:
            self.tips[self.active] = " ".join(self.parts)
            self.active = None

def parse_calendar(source):
    parser = CalendarParser()
    parser.feed(source)
    days = []
    for date, (level, ident, raw_count) in sorted(parser.cells.items()):
        if not 0 <= level <= 4:
            raise ValueError("Unexpected contribution level")
        if raw_count is not None:
            count = int(raw_count)
        else:
            tip = parser.tips.get(ident, "")
            match = re.search(r"\b(No|[\d,]+)\s+contributions?\b", tip, re.I)
            if not match:
                raise ValueError(f"Missing count for {date}")
            count = 0 if match[1].lower() == "no" else int(match[1].replace(",", ""))
        if (count == 0) != (level == 0):
            raise ValueError(f"Inconsistent contribution count for {date}")
        days.append((date, level, count))
    if not 360 <= len(days) <= 371 or any(b[0] - a[0] != dt.timedelta(days=1) for a, b in zip(days, days[1:])):
        raise ValueError("Calendar must contain a contiguous rolling year")
    return days

def render(days, dark=False):
    palette = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"] if dark else ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"]
    ink = "#e6edf3" if dark else "#1f2328"
    muted = "#8b949e" if dark else "#57606a"
    border = "#30363d" if dark else "#d0d7de"
    first = days[0][0] - dt.timedelta(days=(days[0][0].weekday() + 1) % 7)
    columns = (days[-1][0] - first).days // 7 + 1
    width = 54 + columns * 13 + 15
    total = sum(d[2] for d in days)
    title = f"{total:,} contributions in the last year"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 170" width="{width}" height="170" role="img" aria-labelledby="title desc">',
        f'<title id="title">{title}</title>',
        '<desc id="desc">Public GitHub contributions calendar. Each square is one day; darker or brighter green indicates greater activity.</desc>',
        '<style>.week{animation:reveal .36s ease-out both;animation-delay:var(--delay)}@keyframes reveal{from{opacity:0}to{opacity:1}}@media(prefers-reduced-motion:reduce){.week{animation:none}}</style>',
        f'<g font-family="system-ui,-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" fill="{ink}">',
        f'<text x="12" y="20" font-size="14" font-weight="600">{title}</text>',
        f'<rect x="1" y="30" width="{width-2}" height="136" rx="6" fill="none" stroke="{border}"/>'
    ]
    for weekday, name in [(1,"Mon"), (3,"Wed"), (5,"Fri")]:
        parts.append(f'<text x="10" y="{58+weekday*13+9}" font-size="10" fill="{muted}">{name}</text>')
    last_label = -5
    for date, level, count in days:
        col, row = divmod((date-first).days, 7)
        if (date.day <= 7 or date == days[0][0]) and col-last_label >= 4:
            parts.append(f'<text x="{54+col*13}" y="49" font-size="10" fill="{muted}">{date.strftime("%b")}</text>')
            last_label = col
    for col in range(columns):
        parts.append(f'<g class="week" style="--delay:{col*36}ms">')
        for date, level, count in days:
            c, row = divmod((date-first).days, 7)
            if c != col:
                continue
            tip = html.escape(f"{count} contribution{'s' if count != 1 else ''} on {date.isoformat()}")
            parts.append(f'<rect x="{54+c*13}" y="{58+row*13}" width="10" height="10" rx="2" fill="{palette[level]}"><title>{tip}</title></rect>')
        parts.append('</g>')
    x = width-110
    parts.append(f'<text x="{x-27}" y="155" font-size="10" fill="{muted}">Less</text>')
    for i, color in enumerate(palette):
        parts.append(f'<rect x="{x+i*13}" y="146" width="10" height="10" rx="2" fill="{color}"/>')
    parts.append(f'<text x="{x+68}" y="155" font-size="10" fill="{muted}">More</text></g></svg>')
    return "\n".join(parts) + "\n"

def main():
    url = f"https://github.com/users/{USERNAME}/contributions"
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; contribution-calendar)",
        "Accept": "text/html", "Accept-Language": "en-US,en;q=0.9",
        "X-Requested-With": "XMLHttpRequest",
    })
    with urllib.request.urlopen(request, timeout=40) as response:
        days = parse_calendar(response.read().decode("utf-8"))
    from xml.etree import ElementTree
    target = Path("assets")
    target.mkdir(exist_ok=True)
    for name, dark in [("contributions-light.svg", False), ("contributions-dark.svg", True)]:
        svg = render(days, dark)
        ElementTree.fromstring(svg)
        (target / name).write_text(svg, encoding="utf-8")
    print(f"Verified {len(days)} days; {sum(d[2] for d in days)} contributions; {days[0][0]} to {days[-1][0]}")

if __name__ == "__main__":
    main()
