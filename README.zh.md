# chart-first-report-kit

"图表优先"HTML 报告页的小工具包：一套日夜两用的安静配色主题，一个把 Markdown 周记生成成页面的脚本，一个按实测高度排 A4 页、图不和标题分开的 PDF 打印器。

> 界面文字和风格规范是中文；所有示例数据都是虚构的。

![示例报告](docs/screenshot.png)

## 内容

- **纸墨主题**（`theme/`、`docs/paper-ink-style.zh.md`）：不依赖框架的 CSS，颜色令牌、日间 / 夜间、字号层级、组件、三色分类配色（在两种底色上用配色校验脚本验过）；主题用 `data-theme="day|night"`，示例报告页和逐周回顾页自带样式，用 `light|dark` 表示同一件事；规范最后有交付前自查清单和给 AI 的提示词模板。
- **逐周回顾**（`weekly/`）：`week_stats.py` 读一个或多个仓库的 git 记录，按路径正则把提交归到工作线，统计每周、最近一周每天的提交数和可选的决定记录（全部写在 JSON 配置里）；`build_weekly.py` 把 Markdown 周记 + 统计 JSON 生成一页：本周成果、泳道时间线和里程碑、按线堆叠的提交柱图、可折叠周卡片、变化阶梯。工作线用 7 色分类（见 `build_weekly.py` 的 `--c1`～`--c7`）。只用标准库。
- **打印 PDF**（`print/`）：`paginate.js` 把页面拆成块、按实测高度装进 A4 页：标题跟着下文走，图可以略缩以免半页空白，长表和长段落续页；`print_pdf.py` 用无头 Chromium（Playwright）跑它并存 PDF，可选深色。
- **示例**（`examples/`）：虚构的逐周回顾（周记、统计、生成页），虚构的季度报告页（SVG 图、悬停提示、日夜切换）和打出来的 PDF。

## 怎么跑

```bash
python weekly/build_weekly.py examples/weekly/review.md examples/weekly/stats.json out.html
python weekly/week_stats.py examples/weekly/config.json stats.json      # 先把配置里的仓库路径改成你的
pip install playwright && playwright install chromium
python print/print_pdf.py examples/report/report-demo.html report.pdf --dark
```

## 我的角色

个人项目。我定页面风格和排版规矩（结论先行、图有编号标题、每张图带说明、日夜两用），定每个生成器画什么，用 AI 编码代理实现，每页、每份 PDF 看过才收。这些部件是从我给自己项目做的约 40 页图解报告里抽出来的；那些页面是私有的，不在本仓库。

## 许可

MIT，见 LICENSE。主题的颜色和字体令牌最早定在 TaskFlow（团队课程项目）的前端里。
