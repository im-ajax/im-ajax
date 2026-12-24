"""Draws the language and streak panel of the profile README.

Run once a day by .github/workflows/stats.yml, with GH_TOKEN and GH_USER set.
Languages are counted by commits: every commit counts for the main language of its repository."""
import collections
import datetime as dt
import json
import os
import pathlib
import sys
import urllib.request
from html import escape

HERE = pathlib.Path(__file__).parent
COLORS = {
    "HTML": "#ff8a65", "JavaScript": "#f9e27c", "TypeScript": "#7aa2f7", "C": "#a9b4c8", "C++": "#f38bb8",
    "Java": "#f9b17c", "Python": "#74c7ec", "Rust": "#e0a084", "CSS": "#c4a7f5", "Kotlin": "#cba6f7", "Other": "#66738f",
}
TEXT, DIM, EMPTY, CARD, LINE = "#dbe4f5", "#8592ad", "#151c30", "#111728", "#26304a"


def ask(token, query, **variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": variables}).encode(),
        {"Authorization": "Bearer " + token, "Content-Type": "application/json", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        answer = json.load(response)
    if answer.get("errors"):
        raise SystemExit(answer["errors"])
    return answer["data"]["user"]


def fetch(user, token):
    years = ask(token, "query($u:String!){user(login:$u){contributionsCollection{contributionYears}}}", u=user)
    parts = "".join(
        f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z")'
        "{contributionCalendar{weeks{contributionDays{date contributionCount}}}"
        "commitContributionsByRepository(maxRepositories:100){contributions{totalCount}repository{primaryLanguage{name}}}}"
        for y in years["contributionsCollection"]["contributionYears"]
    )
    data = ask(token, "query($u:String!){user(login:$u){" + parts + "}}", u=user)
    days, languages = {}, collections.Counter()
    for year in data.values():
        for week in year["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                days[day["date"]] = day["contributionCount"]
        for item in year["commitContributionsByRepository"]:
            language = item["repository"]["primaryLanguage"]
            if language:
                languages[language["name"]] += item["contributions"]["totalCount"]
    return languages, days


def streaks(days, today):
    active = {dt.date.fromisoformat(d) for d, n in days.items() if n}
    one = dt.timedelta(days=1)
    longest = 0
    for day in active:
        if day - one not in active:
            end = day
            while end in active:
                end += one
            longest = max(longest, (end - day).days)
    day = today if today in active else today - one
    current = 0
    while day in active:
        current += 1
        day -= one
    return current, longest


def percents(languages, rows=6):
    """Whole numbers that add up to 100, small languages grouped under Other."""
    ranked = [(k, v) for k, v in sorted(languages.items(), key=lambda x: (-x[1], x[0])) if v]
    if len(ranked) > rows:
        ranked = ranked[: rows - 1] + [("Other", sum(v for _, v in ranked[rows - 1:]))]
    total = sum(v for _, v in ranked) or 1
    shares = [[k, 100 * v // total, 100 * v % total] for k, v in ranked]
    for row in sorted(shares, key=lambda r: -r[2])[: 100 - sum(r[1] for r in shares)]:
        row[1] += 1
    return [(k, p) for k, p, _ in shares]


def text(x, y, words, size, color, more=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" {more}>{escape(str(words))}</text>'


def draw(name, languages, total, current, longest):
    phone = name.endswith("-m")
    left, blocks = (20, 19) if phone else (28, 21)
    bars = left + (108 if phone else 112)
    out = []
    for i, (language, share) in enumerate(percents(languages)):
        y = 74 + i * 30
        color = COLORS.get(language, "#a6e3a1")
        wait = 0.9 + i * 0.12
        out.append(text(left, y, language, 15, TEXT, f'class="in" style="animation-delay:{wait:.2f}s"'))
        filled = max(1, round(blocks * share / 100))
        for b in range(blocks):
            place = f'x="{bars + b * 11.5:.1f}" y="{y - 12}" width="9.5" height="15" rx="2"'
            out.append(f'<rect {place} fill="{EMPTY}"/>')
            if b < filled:
                out.append(f'<rect class="in" style="animation-delay:{wait + b * 0.05:.2f}s" {place} fill="{color}"/>')
        out.append(text(bars + blocks * 11.5 + 44, y, f"{share}%", 15, color, f'text-anchor="end" class="b in" style="animation-delay:{wait + filled * 0.05:.2f}s"'))
    tiles = [(f"{total:,}", "contributions", "#a6e3a1"), (current, "day streak", "#f9c97c"), (longest, "longest streak", "#7aa2f7")]
    for i, (number, label, color) in enumerate(tiles):
        x, y, w, h = (20 + i * 129, 268, 122, 74) if phone else (466, 58 + i * 62, 346, 54)
        out.append(f'<rect x="{x}.5" y="{y}.5" width="{w}" height="{h}" rx="8" fill="{CARD}" stroke="{LINE}"/>')
        wait = f'style="animation-delay:{1.2 + i * 0.2:.1f}s"'
        if phone:
            out.append(text(x + w / 2, y + 36, number, 25, color, f'text-anchor="middle" class="b in" {wait}'))
            out.append(text(x + w / 2, y + 59, label, 12.5, DIM, 'text-anchor="middle"'))
        else:
            out.append(text(x + 96, y + 36, number, 26, color, f'text-anchor="end" class="b in" {wait}'))
            out.append(text(x + 114, y + 34, label, 15, DIM))
    svg = (HERE / f"{name}.template.svg").read_text(encoding="utf-8").replace("<!--DATA-->", "".join(out))
    (HERE.parent / "assets" / f"{name}.svg").write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        saved = json.loads(pathlib.Path(sys.argv[1]).read_text())
        numbers = (saved["languages"], saved["total"], saved["current"], saved["longest"])
    else:
        langs, calendar = fetch(os.environ["GH_USER"], os.environ["GH_TOKEN"])
        numbers = (langs, sum(calendar.values()), *streaks(calendar, dt.datetime.now(dt.timezone.utc).date()))
    draw("stats", *numbers)
    draw("stats-m", *numbers)
