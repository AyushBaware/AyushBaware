"""Builds the stats cards in profile/ as SVG files. Standard library only."""
import json
import os
import urllib.request

USER = "AyushBaware"
LEETCODE_USER = "Ayush_Baware_10"
FONT = "-apple-system,'Segoe UI',Ubuntu,Helvetica,Arial,sans-serif"

# One colour set for each GitHub theme.
THEMES = {
    "dark": dict(bg="#101826", line="#2c3b57", ink="#E8EEF7", mute="#93A4BC", acc="#F2B84B", teal="#4FC3B0", red="#F07C7C"),
    "light": dict(bg="#F5F7FA", line="#CBD5E3", ink="#142033", mute="#52627A", acc="#9A6400", teal="#0F7A6B", red="#B33A3A"),
}


def post_json(url, body, headers=None):
    """Send a POST request and return the reply as a Python dictionary."""
    all_headers = {"Content-Type": "application/json", "User-Agent": "profile-cards"}
    all_headers.update(headers or {})
    request = urllib.request.Request(url, json.dumps(body).encode(), all_headers)
    with urllib.request.urlopen(request, timeout=30) as reply:
        return json.load(reply)


def fetch_github():
    query = """query($login: String!) { user(login: $login) {
      contributionsCollection { contributionCalendar {
        totalContributions weeks { contributionDays { contributionCount } } } }
      repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
        totalCount
        nodes { languages(first: 10) { edges { size node { name } } } } } } }"""
    headers = {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]}
    reply = post_json("https://api.github.com/graphql",
                      {"query": query, "variables": {"login": USER}}, headers)
    return reply["data"]["user"]


def fetch_leetcode():
    query = """query($name: String!) {
      matchedUser(username: $name) { submitStatsGlobal { acSubmissionNum { difficulty count } } } }"""
    reply = post_json("https://leetcode.com/graphql",
                      {"query": query, "variables": {"name": LEETCODE_USER}},
                      {"Referer": "https://leetcode.com"})
    return reply["data"]


def text(x, y, value, colour, size=15, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" fill="{colour}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{value}</text>')


def wrap(height, colours, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {height}" '
            f'font-family="{FONT}" role="img" aria-label="{label}">'
            f'<rect width="900" height="{height}" rx="14" fill="{colours["bg"]}"/>{body}</svg>')


def github_card(user, c):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in calendar["weeks"]]
    total = calendar["totalContributions"]
    repos = user["repositories"]

    body = text(36, 58, total, c["ink"], 34, 700)
    body += text(36, 82, "contributions in the last year", c["mute"])
    body += text(864, 58, repos["totalCount"], c["ink"], 34, 700, "end")
    body += text(864, 82, "public repositories", c["mute"], anchor="end")

    # One bar per week; the tallest week fills the full 80 pixels.
    tallest = max(weeks) or 1
    step = 828 / len(weeks)
    for i, count in enumerate(weeks):
        bar = max(3, count / tallest * 80)
        colour = c["teal"] if count else c["line"]
        body += (f'<rect x="{36 + i * step:.1f}" y="{185 - bar:.1f}" '
                 f'width="{step - 4:.1f}" height="{bar:.1f}" rx="2" fill="{colour}"/>')

    # Add up code size per language, leaving out markup.
    sizes = {}
    for repo in repos["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name not in ("HTML", "CSS"):
                sizes[name] = sizes.get(name, 0) + edge["size"]
    top = sorted(sizes.items(), key=lambda item: item[1], reverse=True)[:5]
    whole = sum(sizes.values()) or 1
    for i, (name, size) in enumerate(top):
        x = 36 + i * 168
        body += text(x, 227, name, c["ink"], 16, 600)
        body += text(x, 249, f"{size / whole:.0%} of code", c["mute"], 14)
    return wrap(274, c, body, f"{total} GitHub contributions in the last year")


def leetcode_card(data, c):
    stats = data["matchedUser"]["submitStatsGlobal"]["acSubmissionNum"]
    solved = {row["difficulty"]: row["count"] for row in stats}

    body = text(36, 70, solved["All"], c["ink"], 40, 700)
    body += text(36, 96, "LeetCode problems solved", c["mute"])
    rows = [("Easy", c["teal"]), ("Medium", c["acc"]), ("Hard", c["red"])]
    for i, (level, colour) in enumerate(rows):
        y = 42 + i * 34
        share = solved[level] / max(solved["All"], 1)
        body += text(310, y + 5, level, c["ink"])
        body += f'<rect x="390" y="{y - 4}" width="380" height="10" rx="5" fill="{c["line"]}"/>'
        body += f'<rect x="390" y="{y - 4}" width="{max(10, 380 * share):.0f}" height="10" rx="5" fill="{colour}"/>'
        body += text(864, y + 5, solved[level], c["ink"], anchor="end")
    return wrap(142, c, body, f"{solved['All']} LeetCode problems solved")


def main():
    os.makedirs("profile", exist_ok=True)
    failed = []
    for name, fetch, draw in [("github", fetch_github, github_card),
                              ("leetcode", fetch_leetcode, leetcode_card)]:
        try:
            data = fetch()
            cards = {theme: draw(data, colours) for theme, colours in THEMES.items()}
        except Exception as error:
            # Keep yesterday's card instead of publishing a broken one.
            print(f"Skipped {name}: {error}")
            failed.append(name)
            continue
        for theme, svg in cards.items():
            with open(f"profile/{name}-{theme}.svg", "w", encoding="utf-8") as file:
                file.write(svg)
        print(f"Updated {name} cards")
    if "github" in failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
