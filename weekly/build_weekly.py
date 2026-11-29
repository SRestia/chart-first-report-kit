"""Weekly review page: a Markdown log + a stats JSON -> one chart-first HTML page (Paper & Ink tokens, day / night).

Usage:  python build_weekly.py <review.md> <stats.json> <out.html>

Charts: swim-lane timeline (one lane per work line, numbered milestones), commits per week stacked by line,
one collapsible card per week, "this week" hero on top, change ladders at the bottom.

.md conventions (example: examples/weekly/review.md):
  # Title; first paragraphs = lead
  ## 起点 / ## 前史            plain sections
  ## 里程碑                    table | 周 | 线 | 事 | 状态(成/没成) | -> dots on the swim lanes
  ## W5 10-07～10-13           one section per week: **一句话主线**：…; **<line name>**：+ list;
                               **决定** / **没成** / **本事** / **方向** / **进度** / **顺延** / **和上周比**：+ list;
                               **节奏** / **覆盖**：one line
                               **方向** items: "quote" ｜ so what〔source〕 (drawn as quotes on top)
                               **本事** items may start with 方法｜ 工具｜ 判断｜ (three columns on top)
                               a **进度** item like "48 / 400" is drawn as a progress bar
  The last W section is "this week": shown on top with tiles, the per-day chart and the progress bar; its card starts open.
  ## 一路下来的变化            ### 阶梯 <name> lines "W3 | text"; ### 前后对照 a table
  ## 覆盖与核对                plain section
Line names must match the "lines" list in the stats JSON (see week_stats.py).
"""
import sys, re, json, html, math

md_path, stats_path, out_path = sys.argv[1:4]
md = open(md_path, encoding='utf-8').read()
st = json.load(open(stats_path, encoding='utf-8'))
NW = len(st['weeks'])

# lines come from the stats JSON: [[id, name, short], ...]; colour slots 1..7 follow the order (validated categorical palette)
CFG = [l for l in st['lines'] if l[0] != 'misc']
LINES = [(n, i, k + 1 if k < 7 else 0) for k, (i, n, *_) in enumerate(CFG)]
NAME2 = {n: (i, s) for n, i, s in LINES}
SHORT = {l[1]: (l[2] if len(l) > 2 else l[1]) for l in st['lines']}
SHORT.setdefault('杂项', '杂项')
esc = lambda s: html.escape(s, quote=True)


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'〔(.+?)〕', r'<span class="src">\1</span>', s)
    s = re.sub(r'（未核：(.+?)）', r'<span class="tag warn" title="\1">未核</span><span class="unv">\1</span>', s)
    s = re.sub(r'（未核）', r'<span class="tag warn">未核</span>', s)
    s = s.replace('【没成】', '<span class="tag bad">没成</span>').replace('【推翻】', '<span class="tag bad">推翻</span>')
    return s


def table(rows):
    rows = [r for r in rows if not re.match(r'^\|[\s\-:|]+\|$', r)]
    cells = [[c.strip() for c in r.strip().strip('|').split('|')] for r in rows]
    h = '<tr>' + ''.join(f'<th>{inline(c)}</th>' for c in cells[0]) + '</tr>'
    b = ''.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in cells[1:])
    return f'<div class="tw"><table><thead>{h}</thead><tbody>{b}</tbody></table></div>'


def block(text):
    out, lst, tbl = [], [], []

    def flush():
        nonlocal lst, tbl
        if lst:
            out.append('<ul>' + ''.join(f'<li>{inline(x)}</li>' for x in lst) + '</ul>'); lst = []
        if tbl:
            out.append(table(tbl)); tbl = []
    for line in text.splitlines():
        l = line.rstrip()
        if l.startswith('|'):
            if lst: flush()
            tbl.append(l); continue
        if tbl: flush()
        m = re.match(r'^\s*- (.*)', l)
        if m: lst.append(m.group(1)); continue
        flush()
        if not l.strip(): continue
        if l.startswith('### '): out.append(f'<h3>{inline(l[4:])}</h3>')
        else: out.append(f'<p>{inline(l)}</p>')
    flush()
    return '\n'.join(out)


def labeled(body):
    """把 **标签**：内容 / 列表 切成 [(标签, 行内文字, [列表])]。"""
    items = []
    for l in body.splitlines():
        m = re.match(r'^\*\*([^*]+)\*\*[：:]\s*(.*)$', l.strip())
        if m: items.append([m.group(1).strip(), m.group(2).strip(), []]); continue
        m = re.match(r'^\s*- (.*)', l)
        if m and items: items[-1][2].append(m.group(1))
    return items


# ---------- 切节 ----------
parts = re.split(r'^## ', md, flags=re.M)
title = re.search(r'^# (.+)$', parts[0], re.M).group(1).strip()
lead = block(re.sub(r'^# .+$', '', parts[0], flags=re.M))
sec = {}
order = []
for p in parts[1:]:
    h, _, body = p.partition('\n')
    sec[h.strip()] = body; order.append(h.strip())
weeks = [h for h in order if re.match(r'^W\d+ ', h)]

# ---------- 数 ----------
def wcount(d, i): return d.get(str(i), 0)
by_line = st['by_line']
tot = {i: sum(wcount(v, i) for v in by_line.values()) for i in range(1, NW + 1)}
dcnt = {i: len(st.get('decisions', {}).get(str(i), [])) for i in range(1, NW + 1)}
allc = sum(sum(v.values()) for v in st['commits'].values())

# ---------- 图 1：泳道时间线 ----------
ms = []
for r in sec.get('里程碑', '').splitlines():
    c = [x.strip() for x in r.strip().strip('|').split('|')]
    if len(c) >= 4 and re.match(r'^W\d+$', c[0]):
        ms.append((int(c[0][1:]), c[1], c[2], c[3]))
lanes = [n for n, _, _ in LINES]
LW, CW, RH, TOP = 92, 74, 34, 30
W = LW + CW * NW + 8
H = TOP + RH * len(lanes) + 6
svg = [f'<svg class="swim" viewBox="0 0 {W} {H}" style="max-width:{W * 1.4:.0f}px" role="img" aria-label="各工作线逐周泳道与里程碑">']
for i in range(1, NW + 1):
    x = LW + CW * (i - 1)
    svg.append(f'<text x="{x + CW / 2}" y="18" class="ax" text-anchor="middle">W{i}</text>')
lmax = {}
for n, lid, s in LINES:
    if lid in by_line: lmax[lid] = max(by_line[lid].values())
for k, n in enumerate(lanes):
    lid, slot = NAME2[n]
    y = TOP + RH * k
    svg.append(f'<text x="{LW - 10}" y="{y + RH / 2 + 4}" class="lane" text-anchor="end">{SHORT[n]}</text>')
    svg.append(f'<line x1="{LW}" x2="{W - 8}" y1="{y + RH / 2}" y2="{y + RH / 2}" class="lane-rule"/>')
    for i in range(1, NW + 1):
        c = wcount(by_line.get(lid, {}), i)
        if c:
            mx = lmax.get(lid, 1)
            op = 0.12 + 0.5 * math.sqrt(c / mx)
            svg.append(f'<rect x="{LW + CW * (i - 1) + 2}" y="{y + 5}" width="{CW - 4}" height="{RH - 10}" rx="4" '
                       f'fill="var(--c{slot})" fill-opacity="{op:.2f}"><title>{esc(n)} · W{i} · {c} 次提交</title></rect>')
# 里程碑点：同一格多个点横向错开
cellcnt = {}
for j, (w, ln, txt, ok) in enumerate(ms, 1):
    if ln not in NAME2: continue
    k = lanes.index(ln); key = (w, k)
    cellcnt[key] = cellcnt.get(key, 0) + 1
    off = (cellcnt[key] - 1) * 20
    n_in = sum(1 for m in ms if m[0] == w and m[1] == ln)
    cx = LW + CW * (w - 1) + CW / 2 - (n_in - 1) * 10 + off
    cy = TOP + RH * k + RH / 2
    slot = NAME2[ln][1]
    good = ok.startswith('成')
    fill = f'var(--c{slot})' if good else 'rgb(var(--cloud))'
    svg.append(f'<g class="ms"><title>{j}. W{w} {esc(ln)}：{esc(txt)}（{esc(ok)}）</title>'
               f'<circle cx="{cx}" cy="{cy}" r="9" fill="{fill}" stroke="{"rgb(var(--cloud))" if good else f"var(--c{slot})"}" stroke-width="2"/>'
               f'<text x="{cx}" y="{cy + 3.5}" text-anchor="middle" class="msn{"" if good else " hollow"}">{j}</text></g>')
svg.append('</svg>')
mslist = ''.join(
    f'<li class="{"" if ok.startswith("成") else "nogo"}"><span class="mn" style="--c:var(--c{NAME2[ln][1]})">{j}</span>'
    f'<b>W{w}</b> {inline(txt)}{"" if ok.startswith("成") else " <span class=\"tag bad\">没成</span>"}</li>'
    for j, (w, ln, txt, ok) in enumerate(ms, 1) if ln in NAME2)

# ---------- 图 2：按线堆叠柱图 ----------
BW, BG, PH, PL, PB = 54, 74, 190, 44, 26
ymax = max(tot.values())
step = 200 if ymax > 600 else 100 if ymax > 200 else 20 if ymax > 60 else 10  # few weeks / few commits: finer grid
ytop = math.ceil(ymax / step) * step
BWd = PL + BG * NW + 8
bars = [f'<svg class="bars" viewBox="0 0 {BWd} {PH + PB + 22}" style="max-width:{BWd * 1.4:.0f}px" role="img" aria-label="每周提交数，按工作线分色">']
for t in range(0, ytop + 1, step):
    y = 22 + PH - PH * t / ytop
    bars.append(f'<line x1="{PL}" x2="{BWd - 8}" y1="{y}" y2="{y}" class="grid"/><text x="{PL - 6}" y="{y + 4}" class="ax" text-anchor="end">{t}</text>')
stack_order = [(lid, slot, n) for n, lid, slot in LINES] + [('misc', 0, '杂项')]
for i in range(1, NW + 1):
    x = PL + BG * (i - 1) + (BG - BW) / 2
    y0 = 22 + PH
    segs = [(lid, slot, nm, wcount(by_line.get(lid, {}), i)) for lid, slot, nm in stack_order]
    segs = [s for s in segs if s[3]]
    for idx, (lid, slot, nm, c) in enumerate(segs):
        h = PH * c / ytop
        y0 -= h
        top = idx == len(segs) - 1
        hh = max(h - 2, 0.8)
        fill = f'var(--c{slot})' if slot else 'rgb(var(--faint) / .45)'
        if top and hh > 4:
            r = 4
            d = (f'M{x},{y0 + hh} V{y0 + r} Q{x},{y0} {x + r},{y0} H{x + BW - r} Q{x + BW},{y0} {x + BW},{y0 + r} V{y0 + hh} Z')
            bars.append(f'<path d="{d}" fill="{fill}"><title>W{i} · {esc(nm)}：{c} 次</title></path>')
        else:
            bars.append(f'<rect x="{x}" y="{y0}" width="{BW}" height="{hh:.2f}" fill="{fill}"><title>W{i} · {esc(nm)}：{c} 次</title></rect>')
    lab = str(tot[i]) if tot[i] else '无 git'
    bars.append(f'<text x="{x + BW / 2}" y="{22 + PH - PH * tot[i] / ytop - 6}" class="val" text-anchor="middle">{lab}</text>')
    bars.append(f'<text x="{x + BW / 2}" y="{PH + PB + 16}" class="ax" text-anchor="middle">W{i}</text>')
bars.append('</svg>')

legend = ''.join(f'<span class="lg"><i style="background:var(--c{s})"></i>{n}</span>' for n, _, s in LINES)
legend += '<span class="lg"><i style="background:rgb(var(--faint) / .45)"></i>杂项</span>'

# 柱图表格视图（无障碍）
trows = ''.join('<tr><td>W' + str(i) + '</td>' + ''.join(f'<td>{wcount(by_line.get(l, {}), i) or ""}</td>' for l, _, _ in stack_order)
                + f'<td><b>{tot[i] or ""}</b></td></tr>' for i in range(1, NW + 1))
tview = ('<details class="tv"><summary>看表格</summary><div class="tw"><table><thead><tr><th>周</th>'
         + ''.join(f'<th>{SHORT.get(n, n)}</th>' for _, _, n in stack_order) + '<th>合计</th></tr></thead><tbody>' + trows + '</tbody></table></div></details>')

KINDS = ('方法', '工具', '判断')


def kinded(x):
    m = re.match(r'^(方法|工具|判断)｜(.*)$', x)
    return f'<span class="kind">{m.group(1)}</span>{inline(m.group(2))}' if m else inline(x)


# ---------- 周卡片 ----------
cards = []
for h in weeks:
    n = int(re.match(r'^W(\d+)', h).group(1))
    dates = h.split(' ', 1)[1]
    items = labeled(sec[h])
    main = next((t for l, t, _ in items if l == '一句话主线'), '')
    chips = ''.join(f'<span class="chip" style="--c:var(--c{NAME2[l][1]})">{SHORT[l]}</span>' for l, _, _ in items if l in NAME2)
    body = []
    for l, t, lst in items:
        if l == '一句话主线': continue
        if l in NAME2:
            body.append(f'<div class="grp"><h4><i style="background:var(--c{NAME2[l][1]})"></i>{l}</h4><ul>'
                        + ''.join(f'<li>{inline(x)}</li>' for x in lst) + '</ul></div>')
        elif l == '决定':
            li = []
            for x in lst:
                m = re.match(r'^(D\d+|#\d+)\s+(.*)$', x)
                li.append(f'<li><span class="dtag">{m.group(1)}</span>{inline(m.group(2))}</li>' if m else f'<li>{inline(x)}</li>')
            body.append(f'<div class="grp dec"><h4>关键决定</h4><ul>{"".join(li)}</ul></div>')
        elif l == '没成':
            body.append(f'<div class="grp no"><h4>没成和推翻</h4><ul>' + ''.join(f'<li>{inline(x)}</li>' for x in lst) + '</ul></div>')
        elif l == '本事':
            body.append(f'<div class="grp gain"><h4>长出来的本事</h4><ul>' + ''.join(f'<li>{kinded(x)}</li>' for x in lst) + '</ul></div>')
        elif l == '方向':
            body.append(f'<div class="grp dec"><h4>想清楚的方向</h4><ul>' + ''.join(f'<li>{inline(x.replace("｜", "→"))}</li>' for x in lst) + '</ul></div>')
        elif l in ('进度', '顺延', '和上周比'):
            body.append(f'<div class="grp ext"><h4>{l}</h4><ul>' + ''.join(f'<li>{inline(x)}</li>' for x in lst) + '</ul></div>')
        elif l == '节奏':
            body.insert(0, f'<p class="cov" style="margin-top:12px">{inline(t)}</p>')
        elif l == '覆盖':
            body.append(f'<p class="cov">{inline(t)}</p>')
    nums = (f'<span class="nums"><b>{tot[n] or "—"}</b> 提交 · <b>{dcnt[n]}</b> 条决定</span>')
    cards.append(f'''<details class="wk" id="w{n}"{" open" if h == weeks[-1] else ""}><summary>
<span class="wn">W{n}</span><span class="wd">{dates}</span>
<span class="wm">{inline(main)}</span>
<span class="wx">{chips}{nums}</span></summary>
<div class="wb">{"".join(body)}</div></details>''')


# ---------- 本周成果（最后一个 W 节）----------
def week_hero():
    h = weeks[-1]
    n = int(re.match(r'^W(\d+)', h).group(1)); dates = h.split(' ', 1)[1]
    it = {l: (t, lst) for l, t, lst in labeled(sec[h])}
    made = sum(len(lst) for l, (t, lst) in it.items() if l in NAME2)
    fail = sum(1 for x in it.get('没成', ('', []))[1] if '【没成】' in x)
    late = len(it.get('顺延', ('', []))[1])

    def delta(cur, prev):
        if not prev: return ''
        d = cur - prev
        return f'<em>上周 {prev}（{"+" if d >= 0 else "−"}{abs(d)}）</em>'
    tiles = ''.join(f'<div><b>{v}</b><span>{k}</span>{e}</div>' for k, v, e in [
        ('做成或推进的事', made, ''), ('条能复用的本事', len(it.get('本事', ('', []))[1]), ''), ('明确判"没成"', fail, ''), ('顺延到下周', late, ''),
        ('次提交', tot[n], delta(tot[n], tot.get(n - 1, 0))),
        ('条决定', dcnt[n], delta(dcnt[n], dcnt.get(n - 1, 0)))])
    # 按天提交
    daily = st.get('daily', {})
    chart = ''
    if daily:
        ks = list(daily); mx = max(daily.values()) or 1
        bw, gap, ph, pl, top = 46, 22, 150, 8, 22
        wd = pl * 2 + (bw + gap) * len(ks) - gap
        o = [f'<svg class="daily" viewBox="0 0 {wd} {ph + top + 36}" role="img" aria-label="本周每天的提交数">']
        names = st.get('daily_weekdays') or [''] * len(ks)
        for i, k in enumerate(ks):
            c = daily[k]; x = pl + (bw + gap) * i; hh = max(ph * c / mx, 1.5); y = top + ph - hh
            cls = 'd-on' if c >= 0.2 * mx else 'd-off'
            o.append(f'<rect class="{cls}" x="{x}" y="{y:.1f}" width="{bw}" height="{hh:.1f}" rx="3"><title>{k}：{c} 次提交</title></rect>')
            o.append(f'<text x="{x + bw / 2}" y="{y - 6:.1f}" class="val" text-anchor="middle">{c}</text>')
            o.append(f'<text x="{x + bw / 2}" y="{top + ph + 15}" class="ax" text-anchor="middle">{k}</text>')
            if i < len(names) and names[i]:
                o.append(f'<text x="{x + bw / 2}" y="{top + ph + 30}" class="ax" text-anchor="middle">周{names[i]}</text>')
        o.append(f'<line x1="{pl}" x2="{wd - pl}" y1="{top + ph}" y2="{top + ph}" class="lane-rule"/></svg>')
        chart = (f'<div class="panel"><h3 style="margin-top:0">这一周每天的提交数</h3><div class="scroll">{"".join(o)}</div>'
                 f'<p class="note">{inline(it.get("节奏", ("", []))[0])}</p></div>')
    # 进度条
    live = it.get('进度', ('', []))[1]
    bar = ''
    for x in live:
        m = re.search(r'(\d+)\s*/\s*(\d+)', x)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            bar = (f'<div class="prog" role="img" aria-label="已完成 {a}，目标 {b}"><i style="width:{100 * a / b:.1f}%"></i></div>'
                   f'<div class="progl"><span><b>{a}</b> 已完成</span><span>还差 <b>{b - a}</b></span><span>{b}</span></div>')
            break
    lis = lambda key: ''.join(f'<li>{inline(x)}</li>' for x in it.get(key, ('', []))[1])
    quotes = ''
    for x in it.get('方向', ('', []))[1]:
        q, _, rest = x.partition('｜')
        quotes += f'<figure class="q"><blockquote>{inline(q.strip())}</blockquote><figcaption>{inline(rest.strip())}</figcaption></figure>'
    dirbox = (f'<div class="panel dirs"><h3 style="margin-top:0">这周想清楚的方向（引号里是原话）</h3>{quotes}</div>' if quotes else '')
    gains = it.get('本事', ('', []))[1]
    cols = ''
    for kd in KINDS:
        xs = [re.sub(r'^.+?｜', '', g) for g in gains if g.startswith(kd + '｜')]
        if xs:
            cols += f'<div><h4><b>{len(xs)}</b> 条{kd}</h4><ul class="small">' + ''.join(f'<li>{inline(g)}</li>' for g in xs) + '</ul></div>'
    rest_g = [g for g in gains if not re.match(r'^(方法|工具|判断)｜', g)]
    if rest_g:
        cols += '<div><h4>其他</h4><ul class="small">' + ''.join(f'<li>{inline(g)}</li>' for g in rest_g) + '</ul></div>'
    gainbox = (f'<div class="panel gainbox"><h3 style="margin-top:0">这周多出来的本事：以后还能接着用的</h3><div class="g3">{cols}</div></div>' if gains else '')
    livebox = f'<div class="panel"><h3 style="margin-top:0">进度：离目标还有多远</h3>{bar}<ul class="small">{lis("进度")}</ul></div>' if live else ''
    return f"""<section class="hero" id="this-week">
  <div class="eyebrow">本周成果 · W{n} · {dates}</div>
  <h2 class="hmain">{inline(it.get('一句话主线', ('', []))[0])}</h2>
  <div class="stats tiles">{tiles}</div>
  {gainbox}
  {dirbox}
  <div class="two" style="margin-top:16px">{chart}{livebox}</div>
  <div class="two" style="margin-top:16px">
    <div class="panel grp no"><h3 style="margin-top:0">没成和推翻（照实写）</h3><ul class="small">{lis('没成')}</ul></div>
    <div class="panel grp"><h3 style="margin-top:0">和上周比</h3><ul class="small">{lis('和上周比')}</ul></div>
  </div>
  <p class="note">每条线具体做了什么、关键决定、顺延了什么、每条的出处：见下面"每周一张卡"里已展开的 <a href="#w{n}">W{n} 卡片</a>。</p>
</section>"""


hero_html = week_hero()

# ---------- 变化 ----------
chg = sec.get('一路下来的变化', '')
stairs, cmp_html = [], ''
for blk in re.split(r'^### ', chg, flags=re.M)[1:]:
    hh, _, b = blk.partition('\n')
    if hh.startswith('阶梯'):
        name = hh.replace('阶梯', '').strip()
        steps = [l.split('|', 1) for l in b.strip().splitlines() if '|' in l]
        k = len(steps)
        lis = ''.join(f'<li style="--k:{j}"><span class="sw">{w.strip()}</span><span>{inline(t.strip())}</span></li>'
                      for j, (w, t) in enumerate(steps))
        stairs.append(f'<div class="stair"><h3>{name}</h3><ol style="--n:{k}">{lis}</ol></div>')
    elif hh.startswith('前后对照'):
        cmp_html = f'<h3>前后对照</h3>{block(b)}'

first_day = weeks[0].split(' ', 1)[1].split('～')[0] if weeks else ''
page = f'''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>
/* 布局：单栏。顶部总数 → 泳道时间线（每条线一道、里程碑编号）→ 按线堆叠柱图 → 每周折叠卡片 → 变化阶梯。纸墨令牌 + dataviz 校验过的 7 色分类。 */
:root {{
  --paper: 235 233 226; --cloud: 247 246 242; --mist: 228 226 218; --line: 217 214 204;
  --ink: 45 53 49; --steel: 93 101 95; --faint: 135 140 132;
  --sea: 63 111 98; --saffron: 165 128 63; --berry: 164 73 61;
  --c1: #2a78d6; --c2: #eb6834; --c3: #1baf7a; --c4: #eda100; --c5: #e87ba4; --c6: #008300; --c7: #6250d6; --c0: #9a9f97;
  --f-body: MiSans, "Microsoft YaHei", "PingFang SC", system-ui, sans-serif;
  --f-num: "IBM Plex Mono", ui-monospace, Consolas, monospace;
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
  --paper: 23 28 32; --cloud: 31 37 41; --mist: 39 46 50; --line: 55 62 64;
  --ink: 230 227 217; --steel: 180 186 177; --faint: 142 151 142;
  --sea: 127 168 150; --saffron: 199 168 119; --berry: 214 128 112;
  --c1: #3987e5; --c2: #d95926; --c3: #199e70; --c4: #c98500; --c5: #d55181; --c6: #008300; --c7: #9085e9; --c0: #6f7670;
  color-scheme: dark; }} }}
:root[data-theme="dark"] {{
  --paper: 23 28 32; --cloud: 31 37 41; --mist: 39 46 50; --line: 55 62 64;
  --ink: 230 227 217; --steel: 180 186 177; --faint: 142 151 142;
  --sea: 127 168 150; --saffron: 199 168 119; --berry: 214 128 112;
  --c1: #3987e5; --c2: #d95926; --c3: #199e70; --c4: #c98500; --c5: #d55181; --c6: #008300; --c7: #9085e9; --c0: #6f7670;
  color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: rgb(var(--paper)); color: rgb(var(--ink)); font-family: var(--f-body);
  font-size: 15px; line-height: 1.65; font-variant-numeric: tabular-nums; -webkit-font-smoothing: antialiased; }}
.wrap {{ max-width: 1000px; margin: 0 auto; padding-block: 36px 80px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }}
h1 {{ font-size: 30px; line-height: 1.25; margin: 0 0 8px; font-weight: 600; text-wrap: balance; }}
h2 {{ font-size: 19px; font-weight: 600; margin: 0 0 10px; text-wrap: balance; }}
h3 {{ font-size: 15px; margin: 18px 0 8px; font-weight: 600; }}
.eyebrow {{ font-size: 12px; letter-spacing: .12em; color: rgb(var(--faint)); margin-bottom: 6px; }}
.lead p {{ color: rgb(var(--steel)); max-width: 48em; margin: 4px 0; font-size: 14px; }}
p {{ margin: 6px 0; }} ul {{ margin: 4px 0; padding-left: 1.15em; }} li {{ margin: 3px 0; }}
li::marker {{ color: rgb(var(--faint)); }}
code {{ font-family: var(--f-num); font-size: .85em; background: rgb(var(--mist)); padding: 0 4px; border-radius: 4px; word-break: break-all; }}
.src {{ font-size: 11.5px; color: rgb(var(--faint)); margin-left: 4px; }}
.unv {{ font-size: 12px; color: rgb(var(--saffron)); margin-left: 2px; }}
.tag {{ display: inline-block; font-size: 11px; padding: 0 6px; border-radius: 9px; margin: 0 2px; line-height: 17px; vertical-align: 1px; white-space: nowrap; }}
.tag.warn {{ color: rgb(var(--saffron)); border: 1px solid rgb(var(--saffron) / .55); }}
.tag.bad {{ color: rgb(var(--berry)); border: 1px solid rgb(var(--berry) / .55); }}
.stats {{ display: flex; flex-wrap: wrap; gap: 14px 32px; margin: 20px 0 8px; padding: 14px 0; border-top: 1px solid rgb(var(--line)); border-bottom: 1px solid rgb(var(--line)); }}
.stats div {{ display: flex; flex-direction: column; }}
.stats b {{ font-family: var(--f-num); font-size: 24px; font-weight: 500; line-height: 1.2; }}
.stats span {{ font-size: 12px; color: rgb(var(--faint)); }}
section {{ margin-top: 34px; }}
.panel {{ background: rgb(var(--cloud)); border: 1px solid rgb(var(--line)); border-radius: 10px; padding: 16px 18px; }}
.two {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
.two > * {{ min-width: 0; }}
.small {{ font-size: 14px; }}
.small li {{ margin: 2px 0; }}
.legend {{ display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 12.5px; color: rgb(var(--steel)); margin: 4px 0 12px; }}
.lg i {{ display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; vertical-align: -1px; }}
.scroll {{ overflow-x: auto; }}
svg {{ display: block; width: 100%; height: auto; }}
.swim {{ min-width: 640px; }}
.bars {{ min-width: 560px; max-height: 300px; }}
svg text {{ font-family: var(--f-body); }}
.ax {{ font-size: 11px; fill: rgb(var(--faint)); font-family: var(--f-num); }}
.val {{ font-size: 11px; fill: rgb(var(--steel)); font-family: var(--f-num); }}
.lane {{ font-size: 12px; fill: rgb(var(--steel)); }}
.lane-rule {{ stroke: rgb(var(--line)); stroke-width: 1; }}
.grid {{ stroke: rgb(var(--line)); stroke-width: 1; stroke-dasharray: 2 3; }}
.msn {{ font-size: 10px; font-weight: 600; fill: #fff; font-family: var(--f-num); }}
.msn.hollow {{ fill: rgb(var(--ink)); }}
.ms {{ cursor: default; }}
.mslist {{ list-style: none; padding: 0; margin: 12px 0 0; columns: 2; column-gap: 28px; font-size: 13.5px; }}
.mslist li {{ break-inside: avoid; margin: 0 0 5px; display: flex; gap: 7px; align-items: baseline; }}
.mslist b {{ font-family: var(--f-num); font-weight: 500; color: rgb(var(--faint)); font-size: 12px; min-width: 2em; }}
.mn {{ flex: none; width: 18px; height: 18px; border-radius: 50%; background: var(--c); color: #fff; font: 600 10px/18px var(--f-num); text-align: center; }}
.mslist .nogo .mn {{ background: transparent; color: rgb(var(--ink)); box-shadow: inset 0 0 0 2px var(--c); }}
.note {{ font-size: 12.5px; color: rgb(var(--faint)); margin-top: 8px; }}
.tv summary {{ font-size: 12.5px; color: rgb(var(--sea)); cursor: pointer; margin-top: 6px; }}
.tw {{ overflow-x: auto; margin: 8px 0; }}
table {{ border-collapse: collapse; font-size: 13.5px; width: 100%; }}
th, td {{ text-align: left; padding: 6px 9px; border-bottom: 1px solid rgb(var(--line)); vertical-align: top; }}
th {{ font-size: 12px; color: rgb(var(--faint)); font-weight: 500; }}
/* 周卡片 */
.wk {{ background: rgb(var(--cloud)); border: 1px solid rgb(var(--line)); border-radius: 10px; margin: 10px 0; }}
.wk summary {{ list-style: none; cursor: pointer; display: grid; grid-template-columns: auto auto minmax(0, 1fr); gap: 4px 12px; align-items: baseline; padding: 13px 16px; }}
.wk summary::-webkit-details-marker {{ display: none; }}
.wk summary:focus-visible {{ outline: 2px solid rgb(var(--sea)); outline-offset: -2px; border-radius: 10px; }}
.wk summary::after {{ content: "展开"; grid-column: 3; grid-row: 1; justify-self: end; font-size: 12px; color: rgb(var(--sea)); }}
.wk[open] summary::after {{ content: "收起"; }}
.wn {{ font-family: var(--f-num); font-size: 13px; color: rgb(var(--cloud)); background: rgb(var(--ink)); padding: 0 7px; border-radius: 4px; }}
.wd {{ font-family: var(--f-num); font-size: 13px; color: rgb(var(--faint)); }}
.wm {{ grid-column: 1 / -1; font-size: 15.5px; font-weight: 500; }}
.wx {{ grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }}
.chip {{ font-size: 11.5px; padding: 0 7px; border-radius: 9px; line-height: 19px; color: rgb(var(--ink)); background: color-mix(in srgb, var(--c) 18%, transparent); border: 1px solid color-mix(in srgb, var(--c) 55%, transparent); }}
.nums {{ font-size: 12px; color: rgb(var(--faint)); margin-left: auto; }}
.nums b {{ font-family: var(--f-num); font-weight: 500; color: rgb(var(--steel)); }}
.wb {{ padding: 4px 16px 14px; border-top: 1px solid rgb(var(--line)); display: grid; grid-template-columns: 1fr 1fr; gap: 4px 24px; }}
.wb > * {{ min-width: 0; }}
.grp h4 {{ font-size: 12.5px; font-weight: 600; color: rgb(var(--steel)); margin: 12px 0 2px; display: flex; align-items: center; gap: 6px; }}
.grp h4 i {{ width: 9px; height: 9px; border-radius: 3px; display: inline-block; }}
.grp ul {{ font-size: 14px; }}
.dec h4 {{ color: rgb(var(--saffron)); }} .no h4 {{ color: rgb(var(--berry)); }} .gain h4 {{ color: rgb(var(--sea)); }}
.dtag {{ font-family: var(--f-num); font-size: 11.5px; padding: 0 5px; border-radius: 4px; border: 1px solid rgb(var(--saffron) / .6); color: rgb(var(--saffron)); margin-right: 6px; }}
.dec ul, .no ul, .gain ul {{ list-style: none; padding-left: 0; }}
.cov {{ grid-column: 1 / -1; font-size: 12.5px; color: rgb(var(--faint)); margin-top: 10px; }}
.tools {{ display: flex; gap: 14px; justify-content: flex-end; font-size: 12.5px; }}
.tools button {{ font: inherit; color: rgb(var(--sea)); background: none; border: 0; cursor: pointer; padding: 2px 0; }}
.tools button:focus-visible {{ outline: 2px solid rgb(var(--sea)); }}
/* 阶梯 */
.stairs {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }}
.stair h3 {{ margin: 0 0 8px; }}
.stair ol {{ list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column-reverse; gap: 4px; }}
.stair li {{ margin: 0 0 0 calc(var(--k) * 6%); background: rgb(var(--sea) / calc(.08 + var(--k) * .035)); border-left: 3px solid rgb(var(--sea)); border-radius: 0 6px 6px 0; padding: 5px 9px; font-size: 13px; line-height: 1.45; display: flex; gap: 8px; }}
.sw {{ font-family: var(--f-num); font-size: 11.5px; color: rgb(var(--faint)); flex: none; padding-top: 1px; }}
.plain {{ font-size: 14px; }}
/* 本周成果 */
.hero {{ margin-top: 26px; }}
.hmain {{ font-size: 22px; line-height: 1.4; max-width: 30em; }}
.tiles em {{ font-style: normal; font-size: 11.5px; color: rgb(var(--faint)); }}
.hero .panel ul {{ list-style: none; padding-left: 0; }}
.hero .panel li {{ margin: 5px 0; padding-left: 12px; border-left: 2px solid rgb(var(--line)); }}
.hero .no li {{ border-left-color: rgb(var(--berry) / .5); }}
.gainbox, .dirs {{ margin-top: 16px; }}
.g3 {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px 22px; }}
.g3 h4 {{ margin: 4px 0 4px; font-size: 13px; font-weight: 600; color: rgb(var(--sea)); }}
.g3 h4 b {{ font-family: var(--f-num); font-size: 20px; font-weight: 500; margin-right: 2px; }}
.hero .gainbox li {{ border-left-color: rgb(var(--sea) / .5); }}
.q {{ margin: 12px 0; padding-left: 14px; border-left: 3px solid rgb(var(--saffron) / .7); }}
.q blockquote {{ margin: 0; font-size: 15.5px; line-height: 1.6; }}
.q figcaption {{ font-size: 13.5px; color: rgb(var(--steel)); margin-top: 3px; }}
.kind {{ font-size: 11px; padding: 0 6px; border-radius: 9px; margin-right: 6px; line-height: 17px; display: inline-block; color: rgb(var(--sea)); border: 1px solid rgb(var(--sea) / .55); }}
.daily {{ min-width: 420px; }}
.d-on {{ fill: rgb(var(--sea)); }} .d-off {{ fill: rgb(var(--faint) / .55); }}
.prog {{ height: 14px; border-radius: 7px; background: rgb(var(--mist)); overflow: hidden; margin: 10px 0 4px; }}
.prog i {{ display: block; height: 100%; background: rgb(var(--sea)); border-radius: 7px; min-width: 6px; }}
.progl {{ display: flex; justify-content: space-between; font-size: 12.5px; color: rgb(var(--faint)); margin-bottom: 8px; }}
.progl b {{ font-family: var(--f-num); font-weight: 500; color: rgb(var(--ink)); font-size: 15px; }}
.ext h4 {{ color: rgb(var(--steel)); }} .ext ul {{ list-style: none; padding-left: 0; }}
a {{ color: rgb(var(--sea)); }}
@media (max-width: 760px) {{
  .two, .wb, .stairs, .g3 {{ grid-template-columns: 1fr; }}
  .mslist {{ columns: 1; }}
  .nums {{ margin-left: 0; width: 100%; }}
  h1 {{ font-size: 25px; }}
}}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; }} }}
</style>
<div class="wrap">
<div class="eyebrow">{esc(st.get('eyebrow', '每周成果'))}</div>
<h1>{inline(title)}</h1>
<div class="lead">{lead}</div>
<div class="stats">
  <div><b>{NW}</b><span>周 · {first_day} 到 {weeks[-1].split('～')[-1]}</span></div>
  <div><b>{allc:,}</b><span>次提交</span></div>
  <div><b>{sum(dcnt.values())}</b><span>条决定</span></div>
  <div><b>{sum(1 for m in ms if m[3].startswith("成"))} / {sum(1 for m in ms if not m[3].startswith("成"))}</b><span>里程碑：成 / 没成</span></div>
</div>
{hero_html}

<section class="two">
  <div class="panel small"><h2>起点</h2>{block(sec.get("起点", ""))}</div>
  <div class="panel small"><h2>前史</h2>{block(sec.get("前史", ""))}</div>
</section>

<section>
  <h2>{NW} 周，{len(LINES)} 条线：哪条线哪周在忙、哪周出了什么</h2>
  <div class="legend">{legend}</div>
  <div class="panel"><div class="scroll">{"".join(svg)}</div>
  <p class="note">色块越深，那条线那周的提交越多（每条线和自己比）。实心圆点是做成的里程碑，空心是没成的。鼠标停在点上能看说明。</p>
  <ol class="mslist">{mslist}</ol></div>
</section>

<section>
  <h2>每周提交数，按线分色</h2>
  <div class="legend">{legend}</div>
  <div class="panel"><div class="scroll">{"".join(bars)}</div>
  <p class="note">一次提交按它改动最多的文件归到一条线，是粗分；没有提交记录的周是空的。</p>
  {tview}</div>
</section>

<section>
  <div class="tools"><h2 style="margin-right:auto">每周一张卡</h2><button type="button" id="openall">全部展开</button><button type="button" id="closeall">全部收起</button></div>
  {"".join(cards)}
</section>

<section>
  <h2>一路下来的变化</h2>
  <div class="stairs">{"".join(stairs)}</div>
  <div class="panel" style="margin-top:16px">{cmp_html}</div>
</section>

<section class="plain"><h2>覆盖与核对</h2>{block(sec.get("覆盖与核对", ""))}</section>
</div>
<script>
document.getElementById('openall').onclick = () => document.querySelectorAll('.wk').forEach(d => d.open = true);
document.getElementById('closeall').onclick = () => document.querySelectorAll('.wk').forEach(d => d.open = false);
if (location.hash && /^#w\\d+$/.test(location.hash)) {{ const d = document.querySelector(location.hash); if (d) d.open = true; }}
</script>
'''
open(out_path, 'w', encoding='utf-8').write(page)
print('ok', out_path, len(page), 'milestones', len(ms), 'weeks', len(weeks))
