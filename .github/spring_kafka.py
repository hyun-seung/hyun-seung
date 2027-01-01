"""Record the first stable GitHub release containing each Spring Kafka contribution."""
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = "spring-projects/spring-kafka"
FIXES = {
    (5153, "4.2"): "9319ee546c744b0b34ded4a9830696d236dee89b",
    (5153, "4.1"): "347ff52447231a95d08bcc329e0a3db3cf7aea49",
    (5154, "4.2"): "284e463d494976a7961b731aab60b05c1c2b4f36",
    (5154, "4.1"): "e0b7eef290fc40b120e5a65f355fc2c4e412f0c1",
}
SINCE = "2026-12-31T01:32:53Z"


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}"]))


def releases():
    page = 1
    while True:
        batch = api(f"releases?per_page=50&page={page}")
        yield from batch
        if len(batch) < 50 or any(r["created_at"] < SINCE and r["published_at"]
                                  and r["published_at"] < SINCE for r in batch):
            return
        page += 1


def includes(sha, tag):
    comparison = api(f"compare/{sha}...{tag}?per_page=1")
    return comparison["status"] in ("ahead", "identical")


def update(text, candidates, contains):
    for (pr, series), sha in FIXES.items():
        start = f"<!-- kafka-{pr}-{series} -->"
        end = f"<!-- /kafka-{pr}-{series} -->"
        if text.count(start) != 1 or text.count(end) != 1:
            raise ValueError(f"Expected one release slot for #{pr} {series}")
        before, rest = text.split(start)
        current, after = rest.split(end)
        if "\n" in current or "|" in current:
            raise ValueError("Invalid release cell")
        if "/releases/tag/" in current:
            continue
        stable = sorted(
            (r["published_at"], r["tag_name"]) for r in candidates
            if not r["draft"] and not r["prerelease"] and r["published_at"]
            and r["published_at"] >= SINCE
            and re.fullmatch(rf"v?{re.escape(series)}\.[0-9]+", r["tag_name"])
        )
        for published, tag in stable:
            if contains(sha, tag):
                date = datetime.fromisoformat(published.replace("Z", "+00:00"))
                kst = date.astimezone(ZoneInfo("Asia/Seoul"))
                link = f"[{tag}](https://github.com/{REPO}/releases/tag/{tag})"
                prefix = "<br>" if series == "4.1" else ""
                text = before + start + prefix + f"{link}<br>{kst:%Y.%m.%d}" + end + after
                print(f"Found {tag} for #{pr} ({sha[:7]})")
                break
    return text


if __name__ == "__main__":
    path = Path("README.md")
    original = path.read_text(encoding="utf-8")
    result = update(original, list(releases()), includes)
    if result != original:
        path.write_text(result, encoding="utf-8")
    else:
        print("No release updates.")
