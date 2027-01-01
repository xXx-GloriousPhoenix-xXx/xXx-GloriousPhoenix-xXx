"""Draws the charts of the profile README into charts/ (light and dark SVG).

The Stats workflow publishes that folder as the branch `charts`, which the README links to.

Needs only Python and GITHUB_TOKEN. If GitHub's API fails, nothing is written, so the last
good charts stay in the README.
"""
import datetime as dt
import json
import os
import pathlib
import time
import urllib.request
from html import escape

LOGIN = "xXx-GloriousPhoenix-xXx"
WORK = "Projects-Work-xXx-GloriousPhoenix-xXx"
IN_PROGRESS = [(WORK, "art-doomscroll"), (WORK, "petri-illustrator")]
# The languages chart counts these repositories only: the others hold coursework, notebooks and
# generated HTML, which would hide the code written by hand.
LANGUAGE_REPOS = IN_PROGRESS + [("University-Work-xXx-GloriousPhoenix-xXx", "zvit-plus")]
DAYS = 42
OUT = pathlib.Path(__file__).resolve().parents[2] / "charts"

THEMES = {
    "light": dict(bg="#ffffff", border="#e2e2e2", ink="#191919", soft="#666666",
                  grid="#e7e7e7", base="#c2c2c2", bar="#f47230"),
    "dark": dict(bg="#191919", border="#303030", ink="#efefef", soft="#9c9c9c",
                 grid="#303030", base="#474747", bar="#e76624"),
}


def query(text, **variables):
    body = json.dumps({"query": text, "variables": variables}).encode()
    request = urllib.request.Request("https://api.github.com/graphql", body, {
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        "User-Agent": "profile-stats"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                answer = json.load(response)
            if answer.get("errors"):
                raise RuntimeError(answer["errors"])
            return answer["data"]
        except (OSError, RuntimeError):
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def load_calendar():
    data = query("""query($u:String!){user(login:$u){contributionsCollection{
      totalPullRequestContributions
      contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}""",
                 u=LOGIN)["user"]["contributionsCollection"]
    calendar = data["contributionCalendar"]
    weeks = [[(dt.date.fromisoformat(d["date"]), d["contributionCount"])
              for d in w["contributionDays"]] for w in calendar["weeks"]]
    return dict(total=calendar["totalContributions"], weeks=weeks,
                pulls=data["totalPullRequestContributions"])


def load_project(owner, name, today):
    since = today - dt.timedelta(days=DAYS - 1)
    per_day = {since + dt.timedelta(days=i): 0 for i in range(DAYS)}
    cursor = None
    while True:
        repo = query("""query($o:String!,$n:String!,$s:GitTimestamp!,$c:String){repository(owner:$o,name:$n){
          pullRequests(states:MERGED){totalCount}
          latestRelease{tagName}
          defaultBranchRef{target{... on Commit{
            all:history{totalCount}
            recent:history(first:100,since:$s,after:$c){pageInfo{hasNextPage endCursor} nodes{committedDate}}}}}}}""",
                     o=owner, n=name, s=f"{since}T00:00:00Z", c=cursor)["repository"]
        commit = repo["defaultBranchRef"]["target"]
        for node in commit["recent"]["nodes"]:
            day = dt.date.fromisoformat(node["committedDate"][:10])
            if day in per_day:
                per_day[day] += 1
        cursor = commit["recent"]["pageInfo"]["endCursor"]
        if not commit["recent"]["pageInfo"]["hasNextPage"]:
            break
    release = repo["latestRelease"]
    return dict(name=name, commits=commit["all"]["totalCount"],
                pulls=repo["pullRequests"]["totalCount"],
                release="v" + release["tagName"].rsplit("v", 1)[-1] if release else "not yet",
                days=sorted(per_day.items()))


def load_languages():
    sizes = {}
    for owner, name in LANGUAGE_REPOS:
        repo = query("""query($o:String!,$n:String!){repository(owner:$o,name:$n){
          languages(first:50){edges{size node{name}}}}}""", o=owner, n=name)["repository"]
        for edge in repo["languages"]["edges"]:
            sizes[edge["node"]["name"]] = sizes.get(edge["node"]["name"], 0) + edge["size"]
    total = sum(sizes.values())
    return [(name, size / total) for name, size in
            sorted(sizes.items(), key=lambda item: -item[1])[:6]]


def text(x, y, value, size, color, weight=400, anchor="start"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}">{escape(str(value))}</text>')


def column(x, base, width, height, color):
    """A bar standing on `base`, rounded at the top."""
    r = min(4, width / 2, height)
    return (f'<path fill="{color}" d="M{x:.1f} {base:.1f}v{-(height - r):.1f}q0 {-r:.1f} {r:.1f} {-r:.1f}'
            f'h{width - 2 * r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}v{height - r:.1f}z"/>')


def row(x, y, width, height, color):
    """A bar growing to the right, rounded at its end."""
    r = min(4, width)
    return (f'<path fill="{color}" d="M{x:.1f} {y:.1f}h{width - r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}'
            f'v{height - 2 * r:.1f}q0 {r:.1f} {-r:.1f} {r:.1f}h{-(width - r):.1f}z"/>')


def half(height, title, parts, t, side):
    """A card of half the width. Two of them with nothing between make up the width of the wide
    one: the gap is inside the picture, 4 of 420 at the inner edge of each."""
    return svg(420, height, title, parts, t, left=4 if side == "right" else 0, card=416)


def svg(width, height, title, parts, t, left=0, card=None):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" '
            f'font-family="system-ui,-apple-system,\'Segoe UI\',sans-serif">'
            f'<title>{escape(title)}</title>'
            f'<g transform="translate({left})">'
            f'<rect x=".5" y=".5" width="{(card or width) - 1}" height="{height - 1}" rx="12" '
            f'fill="{t["bg"]}" stroke="{t["border"]}"/>' + "".join(parts) + "</g></svg>\n")


def round_up(value):
    step = 1
    while True:
        for factor in (1, 2, 5):
            if step * factor * 2 >= value:
                return step * factor * 2
        step *= 10


def streak(weeks):
    best = run = 0
    for _, count in (day for week in weeks for day in week):
        run = run + 1 if count else 0
        best = max(best, run)
    return best


def contributions(data, t):
    weeks = [(week[0][0], sum(count for _, count in week)) for week in data["weeks"]]
    active = sum(1 for week in data["weeks"] for _, count in week if count)
    parts = [text(28, 38, "Contributions per week, last 12 months", 16, t["ink"], 600)]
    for i, (value, label) in enumerate([
            (data["total"], "contributions"), (data["pulls"], "pull requests"),
            (active, "active days"), (streak(data["weeks"]), "days, longest streak")]):
        parts += [text(28 + i * 198, 86, f"{value:,}", 30, t["ink"], 600),
                  text(28 + i * 198, 108, label, 14, t["soft"])]
    left, right, top, base = 64, 812, 146, 296
    peak = round_up(max(count for _, count in weeks))
    for value in (0, peak // 2, peak):
        y = base - (base - top) * value / peak
        parts += [f'<path d="M{left} {y:.1f}H{right}" stroke="{t["grid"] if value else t["base"]}"/>',
                  text(left - 10, y + 4, f"{value:,}", 13, t["soft"], anchor="end")]
    band = (right - left) / len(weeks)
    best = max(range(len(weeks)), key=lambda i: weeks[i][1])
    last_label = -9
    for i, (start, count) in enumerate(weeks):
        x = left + i * band + 1
        if count:
            height = max(2, (base - top) * count / peak)
            parts.append(column(x, base, band - 2, height, t["bar"]))
            if i == best:
                parts.append(text(x + band / 2 - 1, base - height - 7, f"{count:,}", 13, t["ink"], 600, "middle"))
        if (i == 0 or start.month != weeks[i - 1][0].month) and i - last_label >= 3 and i < len(weeks) - 2:
            parts.append(text(x, base + 21, start.strftime("%b"), 13, t["soft"]))
            last_label = i
    return svg(840, 334, f"{data['total']} contributions in the last 12 months", parts, t)


def languages(data, t):
    parts = [text(24, 38, "Languages in my main projects", 16, t["ink"], 600),
             text(24, 60, "share of code, by size", 13, t["soft"])]
    for i, (name, share) in enumerate(data):
        y = 82 + i * 30
        parts += [text(24, y + 13, name, 14, t["ink"]),
                  row(116, y, max(4, 220 * share / data[0][1]), 16, t["bar"]),
                  text(124 + max(4, 220 * share / data[0][1]), y + 13,
                       f"{share:.0%}" if share >= .01 else "<1%", 13, t["soft"])]
    return half(278, "Languages: " + ", ".join(f"{n} {s:.0%}" for n, s in data), parts, t, "left")


def weekdays(data, t):
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    totals = [0] * 7
    for week in data["weeks"]:
        for day, count in week:
            totals[day.weekday()] += count
    parts = [text(24, 38, "When I code", 16, t["ink"], 600),
             text(24, 60, "contributions by day of the week", 13, t["soft"]),
             f'<path d="M24 236H388" stroke="{t["base"]}"/>']
    for i, count in enumerate(totals):
        middle = 24 + 52 * i + 26
        height = 130 * count / max(max(totals), 1)
        if count:
            parts.append(column(middle - 12, 236, 24, max(2, height), t["bar"]))
        parts += [text(middle, 228 - height, f"{count:,}", 13, t["ink"], anchor="middle"),
                  text(middle, 257, names[i], 13, t["soft"], anchor="middle")]
    return half(278, "Contributions by day of the week: " +
               ", ".join(f"{n} {c}" for n, c in zip(names, totals)), parts, t, "right")


def project(data, t, side):
    parts = [text(24, 38, data["name"], 16, t["ink"], 600)]
    for i, (value, label) in enumerate([(f"{data['commits']:,}", "commits"),
                                        (f"{data['pulls']:,}", "merged PRs"),
                                        (data["release"], "release")]):
        parts += [text(24 + i * 124, 80, value, 24, t["ink"], 600),
                  text(24 + i * 124, 101, label, 13, t["soft"])]
    base, tallest = 206, max(max(count for _, count in data["days"]), 1)
    parts.append(f'<path d="M24 {base}H388" stroke="{t["base"]}"/>')
    band = 364 / DAYS
    best = max(range(DAYS), key=lambda i: data["days"][i][1])
    for i, (_, count) in enumerate(data["days"]):
        if count:
            height = max(2, 64 * count / tallest)
            x = 24 + i * band
            parts.append(column(x + 1, base, band - 2, height, t["bar"]))
            if i == best:
                parts.append(text(min(max(x + band / 2, 34), 378), base - height - 6, count, 13,
                                  t["ink"], 600, "middle"))
    first, last = data["days"][0][0], data["days"][-1][0]
    parts += [text(24, base + 21, f"{first:%b} {first.day}", 13, t["soft"]),
              text(206, base + 21, "commits per day", 13, t["soft"], anchor="middle"),
              text(388, base + 21, f"{last:%b} {last.day}", 13, t["soft"], anchor="end")]
    return half(246, f"{data['name']}: {data['commits']} commits, {data['pulls']} merged pull "
                         f"requests, release: {data['release']}", parts, t, side)


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    calendar = load_calendar()
    langs = load_languages()
    projects = [load_project(owner, name, today) for owner, name in IN_PROGRESS]
    files = {}
    for theme, t in THEMES.items():
        files[f"contributions-{theme}.svg"] = contributions(calendar, t)
        files[f"languages-{theme}.svg"] = languages(langs, t)
        files[f"weekdays-{theme}.svg"] = weekdays(calendar, t)
        for i, data in enumerate(projects):
            files[f"{data['name']}-{theme}.svg"] = project(data, t, ("left", "right")[i % 2])
    OUT.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (OUT / name).write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
