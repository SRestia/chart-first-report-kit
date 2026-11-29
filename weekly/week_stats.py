"""Mechanical weekly stats from git history -> stats JSON for build_weekly.py. Read-only.

Usage:  python week_stats.py <config.json> <out.json>

config.json (example: examples/weekly/config.json):
{
  "start": "2026-09-09T10:00",        first week starts here (local time in "tz")
  "tz": "Asia/Shanghai",
  "weeks": 9,
  "eyebrow": "...",                   optional page eyebrow
  "repos": {"main": "path/to/repo"},  repos to read (relative paths are resolved against the config file)
  "repo_line": {"docs-repo": "docs"}, optional: every commit of that repo goes to one line
  "lines": [["id", "name", "short", "path regex"], ...]   first match wins; no match -> "misc"
  "decisions": {"file": "decisions.md", "regex": "^\\*\\*(D\\d+) · (.+?)\\*\\*（(\\d{4}-\\d\\d-\\d\\d)"}   optional
}
Each commit is assigned to the line its changed files hit most often (a rough split).
"""
import datetime as dt
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

cfg_path = Path(sys.argv[1])
cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
TZ = ZoneInfo(cfg.get("tz", "UTC"))
W0 = dt.datetime.fromisoformat(cfg["start"]).replace(tzinfo=TZ)
NW = int(cfg.get("weeks", 9))
LINES = [(i, n, s, re.compile(rx)) for i, n, s, rx in cfg["lines"]]
SKIP = re.compile(r"(^|/)(README\.md|\.gitignore)$")
WD = "一二三四五六日"


def week_of(t):
    k = (t - W0) // dt.timedelta(days=7)
    return k + 1 if 0 <= k < NW else (0 if k < 0 else 99)


def wlabel(i):
    s = (W0 + dt.timedelta(days=7 * (i - 1))).date()
    return f"W{i} {s:%m-%d}~{s + dt.timedelta(days=6):%m-%d}"


def line_of(path):
    for lid, _, _, rx in LINES:
        if rx.search(path):
            return lid
    return "misc"


out = {"eyebrow": cfg.get("eyebrow", "每周成果"), "weeks": {i: wlabel(i) for i in range(1, NW + 1)},
       "lines": [[i, n, s] for i, n, s, _ in LINES] + [["misc", "杂项", "杂项"]], "commits": {}, "by_line": {}}
daily = Counter()
for name, path in cfg["repos"].items():
    repo = (cfg_path.parent / path).resolve()
    log = subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(repo), "log", "--all", "--format=@@%h|%aI", "--name-only"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    cnt, seen, commits, cur = Counter(), set(), [], None
    for line in log.splitlines():
        if line.startswith("@@"):
            h, iso = line[2:].split("|", 1)
            if h in seen:
                cur = None
                continue
            seen.add(h)
            t = dt.datetime.fromisoformat(iso).astimezone(TZ)
            cur = week_of(t)
            cnt[cur] += 1
            if cur == NW:
                daily[f"{t:%m-%d}"] += 1
            commits.append([cur, Counter()])
        elif line.strip() and cur is not None:
            fp = line.strip().strip('"')
            if not SKIP.search(fp):
                commits[-1][1][line_of(fp)] += 1
    out["commits"][name] = dict(sorted(cnt.items()))
    for w, c in commits:
        lid = cfg.get("repo_line", {}).get(name) or (c.most_common(1)[0][0] if c else "misc")
        out["by_line"].setdefault(lid, Counter())[w] += 1
out["by_line"] = {k: dict(sorted(v.items())) for k, v in out["by_line"].items()}
last = (W0 + dt.timedelta(days=7 * (NW - 1))).date()
days = [last + dt.timedelta(days=k) for k in range(7)]
out["daily"] = {f"{d:%m-%d}": daily.get(f"{d:%m-%d}", 0) for d in days}
out["daily_weekdays"] = [WD[d.weekday()] for d in days]

dec = cfg.get("decisions")
if dec:
    txt = (cfg_path.parent / dec["file"]).read_text(encoding="utf-8")
    ds = defaultdict(list)
    for m in re.finditer(dec["regex"], txt, re.M):
        d = dt.datetime.fromisoformat(m.group(3) + "T12:00").replace(tzinfo=TZ)
        ds[week_of(d)].append(f"{m.group(1)} {m.group(3)[5:]} {m.group(2)}")
    out["decisions"] = dict(sorted(ds.items()))

Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
for k, v in out["commits"].items():
    print(k, v)
