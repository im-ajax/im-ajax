"""Draws the contribution graph of the profile README.

Run once a day by .github/workflows/graph.yml, with GH_TOKEN and GH_USER set.
A JSON file of {date: count} can be given as an argument instead."""
import datetime as dt
import json
import os
import pathlib
import sys
import urllib.request

HERE = pathlib.Path(__file__).parent
GREEN, EMPTY = "#a6e3a1", "#151c30"
QUERY = (
    "query($u:String!){user(login:$u){contributionsCollection{contributionCalendar"
    "{weeks{contributionDays{date contributionCount}}}}}}"
)


def fetch(user, token):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"u": user}}).encode(),
        {"Authorization": "Bearer " + token, "Content-Type": "application/json", "User-Agent": "profile-graph"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        answer = json.load(response)
    if answer.get("errors"):
        raise SystemExit(answer["errors"])
    weeks = answer["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}


def draw(days, name, weeks, left, step, size):
    last = dt.date.fromisoformat(max(days))
    sunday = last - dt.timedelta(days=(last.weekday() + 1) % 7)
    first = sunday - dt.timedelta(weeks=weeks - 1)
    shown = {d: n for d, n in days.items() if d >= first.isoformat()}
    counts = sorted(n for n in shown.values() if n)
    strong = counts[int(len(counts) * 0.85)] if counts else 1
    cells = []
    for i in range(weeks * 7):
        day = first + dt.timedelta(days=i)
        if day > last:
            break
        n, week, row = shown.get(day.isoformat(), 0), i // 7, i % 7
        place = f'x="{left + week * step:.1f}" y="{56 + row * 16}" width="{size}" height="13" rx="3"'
        cells.append(f'<rect {place} fill="{EMPTY}"/>')
        if n:
            shade = 0.45 + 0.55 * min(1, n / strong)
            pulse = f'<g class="p" style="animation-delay:-{(week * 7 + row * 3) % 9 / 2}s">' if n >= strong else "<g>"
            late = f"animation-delay:{0.9 + week * 1.4 / weeks:.2f}s"
            cells.append(f'{pulse}<rect class="c" style="{late}" {place} fill="{GREEN}" fill-opacity="{shade:.2f}"/></g>')
    svg = (HERE / f"{name}.template.svg").read_text(encoding="utf-8")
    svg = svg.replace("<!--CELLS-->", "".join(cells)).replace("{{TOTAL}}", f"{sum(shown.values()):,}")
    (HERE.parent / "assets" / f"{name}.svg").write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        data = json.loads(pathlib.Path(sys.argv[1]).read_text())
    else:
        data = fetch(os.environ["GH_USER"], os.environ["GH_TOKEN"])
    draw(data, "graph", 53, 28, 14.8, 11.8)
    draw(data, "graph-m", 26, 20, 14.7, 11.7)
