# Daily Fetch Workflow

> **目标读者:Claude 本身**。当用户说"跑今日新闻"、"daily fetch"、"跑今天的新闻"时执行这个流程。

---

## 运行前依赖

- 首次运行需安装: `! python -m pip install feedparser`

## 模式判断

用户可能说三种话,对应三种模式:

| 用户说的话 | 模式 | 执行 |
|------|------|------|
| "跑今日新闻" / "daily fetch" / "跑今天的新闻" | **默认**(自动分两阶段)| 依次执行 Phase 1 和 Phase 2,合并到同一份 daily 文件 |
| "只跑国外组" / "daily fetch overseas" | **仅 Phase 1** | 只执行 Phase 1,写入/追加 daily 文件的国外 section |
| "只跑国内组" / "daily fetch china" | **仅 Phase 2** | 只执行 Phase 2,写入/追加 daily 文件的国内 section |

**全自动(2026-10-11 重申)**:任何模式都由 Claude 自行筛选、核查、评级并直接写入和发布,**不生成编号候选清单、不等待用户选稿**。2026-10-08 ~ 10-11 Codex 临时接替期间使用过的「候选 → 用户选 → 发布选中项」流程已废止。筛选标准是:24 小时窗口内 + 与自动驾驶相关 + 事实与首发时间核查通过 → 全部收录(按 ⭐ 评级区分优先级);核查不通过的不写正文,在「📊 本次运行统计」下列「核查后暂缓」并写明原因。

**关键**:无论哪种模式,**都写入同一个文件** `data/daily/YYYY-MM-DD.md`。如果文件已存在,不要覆盖整个文件,**只更新对应 section**(国外 section 或国内 section)。

**抓取入口变更**:
- 召回统一走 Python 抓取器(公司 + 关键词 + 时间窗),不再以 `archive/legacy-fetch/sources.md` 的 tier URL fetch 作为主流程。
- `archive/legacy-fetch/sources.md` 仅作历史归档与兜底参考,默认不执行批量 fetch。

**数据来源（五类，全部并存，一次运行同时跑完）**:
| 来源类型 | 说明 | 链接质量 | 配置位置 |
|------|------|------|------|
| Track A：Google News RSS | 按公司名 + 关键词搜索，覆盖全量媒体报道，但受 Google 权重压制，地方小报容易被淹没 | ⚠️ 搜索链接（见下方「链接策略」） | `competitors.md` 国外/国内公司列表 |
| Track B：本地媒体 site: 查询 | 对每家公司在其运营城市的指定本地媒体发起 `site:xxx.com` 专项查询，绕过 Google 权重，补漏地方 TV 台 / 地方报 | ⚠️ 搜索链接 | `data/local_media.json` |
| Track C：行业媒体 RSS | 综合财经/科技/汽车媒体大盘源（Electrek、CnEVPost、36氪、财新、华尔街见闻…），**必过主题关键词** | ✅ 发布方真实永久链接 | `competitors.md` → `## 行业媒体 RSS` |
| 直接订阅 RSS | 公司官方博客/新闻室 + X(Twitter) via RSSHub | ✅ 发布方真实永久链接 | `competitors.md` → `## 直接订阅 RSS` / `## X（Twitter）RSS 订阅` |
| ~~Reddit 社区热帖~~ | **2026-12-10 停用**：Reddit 已关闭 RSS | — | — |

**Track C 工作原理（2026-09-01 新增）**:
- 与「直接订阅 RSS」的关键差别：公司新闻室条条相关，**不过滤**；Track C 是综合大盘源，绝大多数内容与自动驾驶无关，**每条必须命中 `MEDIA_TOPIC_KEYWORDS`**（定义在 `scripts/python_rss_fetch.py`）才进入管线。约 350 条原始条目 → 过滤后约 15 条。
- 解析靠 section 标题区分：`FILTERED_FEED_SECTIONS` 里的 section 打 `filtered=True`，其余走原逻辑。**两种模式完全并存，Track B / Track A 行为未做任何改动。**
- Track C 的独特价值有两点，都不是 Track A 能替代的：
  1. **链接质量**：返回发布方真实永久 URL，不经 Google News 包装，不存在过期/搜不到问题
  2. **补公司无关的新闻**：Track A 是按公司名检索的，**监管/政策类新闻往往不含任何公司名，会被结构性漏掉**。实测 2026-08-31「商务部等三部门发布车联网及自动驾驶数据合规指引」就是只有 Track C 抓到（36氪 + 华尔街见闻 + 界面 三源命中），Track A 全部漏掉。
- ⚠️ RSSHub **没有汽车垂直媒体路由**（汽车之家 / 第一电动 / 盖世汽车 / 懂车帝 / 车东西均不存在），这部分仍只能靠 Track A 搜索召回。

---

## 链接策略（source_url 怎么来的，为什么有两种）

写 daily 和 daily.json 时，`url` 字段有两种形态，**要能分辨**：

**① 真实永久链接**（Track C / 直接订阅）
形如 `https://electrek.co/2026/08/31/tesla-driver-assist-stopped-freeway-mesa/`。直接用，最优。

**② 搜索链接**（Track B / Track A）
形如 `https://www.google.com/search?q="标题" site:electrek.co`。

**为什么不能给真实链接**：Google News RSS 返回的是 `CBMi…/AU_yqL…` 包装 URL，几天后失效。已实测排除全部还原方案——base64 解码（新格式解不出）、Google `batchexecute` 私有接口（4.9 秒/条且返回值已无 URL）、302 跳转（只跳到另一个包装）、Bing News RSS（已废弃）、DuckDuckGo（限流且有假阳性）。**这条路是死的，不要再试。**

**因此搜索词按"结果可复现"来构造**（`_make_search_url()`）：
1. 去掉 Google 给每条标题追加的 ` - 发布方` 后缀（纯噪音）
2. 标题加引号做精确短语匹配，避免松散关键词的排序漂移
3. 已知发布方域名时加 `site:` 限定，防止转载版和同题文章抢排名
4. **用 `www.google.com` 网页搜索，不用 `news.google.com`** —— 新闻索引有时效衰减，几个月后旧文会掉出索引，这正是归档链接慢慢失效的原因；网页索引会长期保留
5. 中文走百度且**不加 `site:`** —— 国内转载极多、百度对 UGC 子域收录不稳，加了经常零结果；不限定反而稳定能找到同一篇的某个副本

**优先级**：同一事件如果 Track C 和 Track A 都抓到，**优先采用 Track C 的真实链接**作为权威源，Track A 的搜索链接降为辅助源。

**Track B 工作原理**:
- 脚本读取 `data/local_media.json`，对每个 `(公司, 站点)` 组合构建 `"CompanyName" site:outlet.com` 查询
- **非英语市场先查 Google News 收不收录**（2026-12-14 Verne 教训）：Google News 没有克罗地亚版（`hl=hr` 会被跳回美国英文版），N1、Net.hr、Index 等基本不收录，`site:` 查询永远 0 条。这类市场在 local_media.json 里写 **Bing 条目** `{"city": "…", "bing": "Verne robotaksi", "lang": "hr"}`，脚本改走 Bing News（按时间倒序、返回原文真实链接）。检索式用当地语言写，覆盖标题里不出现公司名的写法（如「Rimčev robotaksi」）。新增海外市场时先用 Bing 和 Google 各搜一次当地近期报道，看哪边有结果再决定
- Track B 和 Track A 结果合并后走统一 URL 去重，同一篇文章只保留一条

**Track B 的相关性判定有两条通路**（`is_relevant_local_media()`，2026-09-09 起）:

1. **标题含公司名或别名** —— 美国本地媒体的常态，公司名本身就是新闻主体（"Waymo car floods road"）。不要求 AV 关键词，因为本地 TV 台标题常用非技术表述
2. **标题不含公司名，但明确是 AV 主题**（命中 `MEDIA_TOPIC_KEYWORDS`）—— 因为 `"公司名" site:域名` 这个查询**已经保证正文含公司名**，标题再过滤一次属于过度过滤

**为什么必须有第 2 条**：海湾、亚洲、欧洲媒体写的是运营方或城市，不是技术供应商——"Driverless robotaxis now available in Abu Dhabi"（不提 WeRide）、"RoboTaxi test ride at Autonomous e-Mobility Forum 2026"（不提 Pony.ai）。只认第 1 条时，**国内出海玩家的海外报道几乎全军覆没**（实测 7 天窗口 60 个站点命中 0 条，修好后命中 3 条）。同类误杀也发生在美国的监管新闻上——"Minneapolis may require driverless vehicles to have someone in the driver's seat" 标题里没有 Waymo。

第 2 条仍能挡住 `site:` 查询附带返回的栏目页与无关文章（"Business - Qatar"、"tag - Gulf Times"、"PM Lee starts week-long China visit"），因为它们不含 AV 关键词。

**⚠️ 运行组的归属**：脚本的 Track B 遍历 `local_media.json` 的**全部 key**，但只在 `--group overseas`（或 `all`）时运行。因此**国内出海玩家（萝卜快跑 / 文远知行 / 小马智行）的海外本地媒体结果会落在 `raw_news_overseas.json`，不在 `raw_news_china.json`**。写 daily 时按公司归入国内 section，但取数要去国外那份 JSON 里找。

**`data/local_media.json` 维护规范**:
- site 字段填纯域名，不含 `https://`，例如 `ksat.com`
- 每季度核查一次：各公司是否有新城市；旧条目是否仍有效

---

### 🔁 强制触发：抓到「地域动作」就必须当场刷新 local_media.json

**这是 Phase 1 / Phase 2 写入 daily 时的必做检查，不是可选项。**

只要当天新闻里出现下列任一情形，**立刻**去核对 `data/local_media.json` 里该公司在该城市/地区是否已有条目：

| 触发情形 | 例子 |
|---|---|
| **新开城 / 开服** | Waymo 在丹佛、圣迭戈、坦帕向公众开放 |
| **扩区**（已有城市扩大服务范围） | Tesla 达拉斯 Robotaxi 服务区扩大 50% |
| **进入商业运营**（从测试转收费） | 某公司在某市开始付费载客 |
| **开始路测 / 车队进驻** | Zoox 测试车队进驻休斯顿、圣迭戈 |
| **宣布筹备 / 开始测绘** | Waymo 开始测绘辛辛那提及北肯塔基 |

**为什么必须当场做**：Track B 是靠这份清单发起 `site:` 查询的。清单没有的城市，**后续该地所有本地报道都会被结构性漏掉**——地方 TV 台和地方报的事故、投诉、社区反弹这类新闻，Track A 的 Google News 权重根本压不出来，而这些恰恰是最有价值的一手信号。

**操作步骤**：

1. 确认该公司在 `data/local_media.json` 下是否已有该城市条目
2. 没有就补：**优先复用同一城市在其他公司下已验证过的站点**（同城媒体是通用的，直接抄），再补当天实际报出这条新闻的本地源
3. 每个城市至少 **主报 1 家 + 主要 TV 台 2 家**
4. 补完**当场验证**能抓到东西，否则等于白加：

```bash
python -c "
import sys; sys.path.insert(0,'scripts')
from pathlib import Path
from datetime import datetime,timedelta
from python_rss_fetch import CN_TZ, load_local_media, fetch_local_media_news
end=datetime.now(CN_TZ); start=end-timedelta(hours=48)
lm=load_local_media(Path('data/local_media.json'))
sites=[s for s in lm['<公司名>'] if s['city']=='<City ST>']
items,errs=fetch_local_media_news('<公司名>',sites,start,end)
print(f'命中 {len(items)} 条, 错误 {len(errs)}')
for i in items: print(' ', i['source'][:24], i['title'][:60])
"
```

5. 在当天给用户的汇报里**说明补了哪些城市**

**实例（2026-09-02）**：Waymo 开三城时，丹佛/圣迭戈/坦帕清单里已有，所以三地本地媒体全部命中；但 **Zoox 宣布进驻休斯顿和圣迭戈时清单里没有**，当天 Zoox 的消息只能靠 Track A 捡回来。事后补了 9 个站点（Zoox 12 → 21）。**这就是漏配的实际代价。**

**当前覆盖**（2026-10-19，共 331 个查询组合）：Waymo（136 站点 / 33 城市）、Tesla（41 站点 / 13 城市）、小马智行 (Pony.ai)（28 站点 / 8 城市）、Zoox（27 站点 / 7 城市）、萝卜快跑 (Apollo Go / Baidu)（23 站点 / 6 城市）、文远知行 (WeRide)（19 站点 / 6 城市）、Uber（16 站点 / 4 城市）、Aurora Innovation（13 站点 / 6 城市）、Motional（11 站点 / 3 城市）、Wayve（8 站点 / 2 城市）、May Mobility（6 站点 / 3 城市）、Nuro（3 站点 / 1 城市）

2026-10-19 批量补充：Waymo 慕尼黑 / 奥兰多 / 新加坡 / 波特兰 / 橙县，Tesla 圣安东尼奥 / 明尼阿波利斯，Zoox 亚特兰大，小马智行卢森堡，新增 Nuro（湾区）。实测未收录：Wayve 巴黎（3 家法媒零命中，且仅为展示性试驾）、MOIA 奥兰多 / 汉堡 / 洛杉矶（"MOIA" 查询基本零命中，当地报道多用 "MOIA America" / "Beep"）。**德语等非英语媒体在 Track B 的英文 Google News 版本里几乎查不到**（慕尼黑 5 家只有 sueddeutsche.de 有命中），欧洲非英语城市要优先挑英文站或全国性大报。

国内出海三家于 2026-09-09 纳入：**萝卜快跑**（香港 / 迪拜 / 阿布扎比 / 伦敦 / 圣加仑 / 首尔）、**文远知行**（阿布扎比 / 迪拜 / 利雅得 / 新加坡 / 苏黎世 / 马德里）、**小马智行**（多哈 / 迪拜 / 新加坡 / 首尔 / 萨格勒布）。

---

## 日期限定查询与补跑（2026-10-05 加入）

**Google News 查询默认带 `after:/before:` 日期限定**（`date_scope()`，窗口前后各放宽一天，最后仍按北京时间 09:00→09:00 精确过滤）。不带时 Google 按相关度返回约 100 条、横跨数月，窗口内只剩零星几条：2026-10-05 实测当天窗口「Zoox」1 条 vs 4 条、「文远知行」0 vs 4；6 天前的窗口「Waymo」3 vs 15。每个查询先跑带日期的版本，配额不满再回退原查询。

**补跑某天**：`--date YYYY-MM-DD` 即对应该日窗口，可直接回溯。注意：

- **Google News 部分可回溯**（日期限定后召回接近常态）；**官方新闻室与 X 的 RSS 不可回溯**（feed 只保留最近若干条），补跑日的社区热帖会偏少，在统计里注明
- **德州 DMV 不可回溯**：脚本只读当前状态，补跑期间的变化只能作为累计数写进运行当天
- **多天并行别超过两天**：4 个进程同时跑会触发 Google News 429；国外组单天约 30–35 分钟、国内组约 15 分钟
- 经本地代理（127.0.0.1:7890）的请求会间歇性在 TLS 握手时中断，报 `urlopen [Errno 2] No such file or directory`。2026-10-07 前它会被误判成 `TWITTER_AUTH_EXPIRED`（X 源）或「静默源」（其他源），Google News 查询则静默返回空；现在所有 feed 请求遇网络层错误都重试 3 次，仍失败的记为 warning 级 `network_error`。看到 `network_error` 不用去更新凭证，大量出现时先查本地代理
- 旧闻重推在补跑时更多（车家号、股评站尤其常见），写入前逐条核实原始日期

## 时间窗口(严格执行)

- 覆盖窗口:**前一日 09:00 ~ 当日 09:00 (北京时间),严格 24 小时**
- **硬规则**:任何新闻的发布日期如果不在这个窗口内,**一律丢弃,不写入 daily 文件**。包括:
  - 比窗口早超过 24 小时的新闻(即使你觉得"重要")
  - 没有明确发布日期、只能猜测的新闻
  - 聚合页里发布日期是去年或几个月前的旧闻
- **不允许**"我觉得这条很重要,虽然是上周的,所以也写进来"。这种判断留给周报阶段,daily 只管 24 小时
- 唯一例外:如果一条新闻昨天发布、但今天才被中文媒体转载,以**原始发布日期**为准。如果原始日期不在窗口内,丢弃

## 抓取时如何过滤(必须执行)

每次 Python RSS 抓取后:
1. **首先解析每条新闻的发布时间**
2. **只保留在时间窗口内的条目**,其他全部丢弃
3. 对于没有清晰发布日期的条目,**默认丢弃**(不要假设是今天)
4. 如果公司返回结果为 0 条或全部超窗,标记"过去 24 小时无相关新闻",**不要硬编**

---

## Phase 1:国外组

### 步骤 1.1:Python 召回（国外公司）

- 执行命令:
  - `! python scripts/python_rss_fetch.py --group overseas --date YYYY-MM-DD --output data/tmp/raw_news_overseas.json`
- 脚本**同时运行 Track A（全局搜索）和 Track B（本地媒体 site: 查询）**，输出合并去重后的同一份 JSON
- 脚本会读取 `competitors.md` 的国外公司清单与 `## 搜索关键词`（Track A），以及 `data/local_media.json`（Track B）
- 抓取规则(基于 Google News RSS):
  - 重点公司(⭐):中英双语各抓,每语种最多 10 条
  - 普通公司:默认英文抓取,每语种最多 5 条(必要时补中文)
- 仅保留时间窗口内新闻,输出标准化 JSON 字段:
  - company
  - title
  - published_at
  - source
  - url
  - summary
  - lang

### 步骤 1.2:Claude 直接读 JSON、去重总结并写入国外 section

- 读取 `data/tmp/raw_news_overseas.json`
- Claude 直接对 JSON 做去重 + 结构化总结,**无需调用外部 API**:
  - URL 归一化去重 + 标题/摘要语义去重
  - 同一事件保留主来源 + 辅助来源
  - 按公司维度整理后,按下方格式**直接写入** `data/daily/YYYY-MM-DD.md` 的国外 section
- 无中间产物文件

**⚠️ 必做：写入前对每条新闻核查真实发布日期**

RSS 的 `pubDate` 不可靠——Google News 会把旧文章重新推到 feed 顶部，`pubDate` 刷新为今天，但文章本身可能是几个月前的。核查步骤：

1. **优先从 URL 中提取日期**：许多文章 URL 包含发布日期，常见格式：
   - `/2026/03/15/`、`/20260315/`、`-2026-03-15-`、`_20260315_`
   - `?date=20260315`、`/2026-03/`
   - 示例：`chejiahao.autohome.com.cn/info/24991288` → 无日期，需看摘要
   - 示例：`techcrunch.com/2026/03/15/waymo-...` → 真实日期 2026-03-15

2. **其次从文章摘要/标题中找日期**：RSS 摘要里通常会提到原文发布时间

3. **判断规则**：
   - 若 URL 或摘要中的日期比 `pubDate` **早超过 3 天** → 以该日期为真实发布日期
   - 若真实发布日期**不在 24 小时窗口内** → **丢弃这条，不写入 daily**
   - 若无法从 URL 和摘要判断日期，且 `pubDate` 在窗口内 → 保留，但写入时注明"日期待核实"

4. **写入 `原始发布日期` 字段时必须是核查后的真实日期**，不能直接复制 RSS `pubDate`

### 格式规范:国外 section（供步骤 1.2 参考）

按以下 markdown 格式写入 `data/daily/YYYY-MM-DD.md` 的 `## 国外 L4` 等 section:

```markdown
# Robotaxi Daily YYYY-MM-DD

## 国外 L4

### Waymo
- ⭐⭐ **Waymo:X月X日,事件标题一句话。**

  详细内容分 2-3 个段落,每段 2-3 句话,总计 6-8 句话(约 250-320 字)。包含:
  - 第一段:核心事实 + 关键数据(数字、地点、参与方、时间线)
  - 第二段:技术细节或背景信息(为什么做、如何做、影响范围)
  - 第三段(可选):推送计划、行业分析、多源信息补充

  **加粗重点词汇**:日期、产品名、地名、关键数字、核心功能、公司名等事实元素。

  - **原始发布日期**:YYYY-MM-DD(从源页面抓取的真实日期,不是今天的日期)
  - 权威源: [源网站名 日期](url)
  - 辅助源: [源网站名](url)

- ⭐ **Waymo:另一条新闻...**
  ...

### Tesla
...

### Zoox / Cruise / Wayve / Aurora / Nuro
(过去24h无相关新闻。)

---

## 国外出行平台

### Uber / Lyft / Grab
...

---

## 国外 OEM / Tier1
...
```

### ⭐ 评级标准（2026-09-02 起由 Claude 自行判断，不再人工勾选）

原先的「实习生逐条把 `[ ]` 改成 `[x]`」流程**已取消**。评级现在就是重要性判断本身，请按下表打分：

| 评级 | 含义 | 典型例子 |
|------|------|------|
| ⭐⭐⭐ | 改变竞争格局或需要向上汇报 | 开城/开服、重大事故与监管处罚、财报与关键财务拐点、重大合作与并购、技术路线级发布 |
| ⭐⭐ | 值得知道，但不改变判断 | 功能更新、区域小幅扩张、高管公开表态、供应链动向、单一分析师观点 |
| ⭐ | 存疑或边缘 | 未经证实的传闻、二手转述、纯股价波动、社区讨论帖 |

**⚠️ 两条硬规则，防止过度筛选：**

1. **拿不准就往高了给，不要往低了给。** 漏掉一条真新闻的代价，远大于多留一条普通新闻。
2. **⭐ 也必须写进 daily 文件、也必须发布**。低评级 ≠ 不写。评级只影响阅读优先级，不是过滤器——真正的筛选发生在周报选稿阶段。

不要因为「感觉不够重要」就在写入前丢弃条目：只要在 24 小时窗口内、且与自动驾驶相关，就应该出现在 daily 里。

**格式要点**:
- 公司名作为 `###` 标题
- 没新闻的公司合并成 `### 公司A / 公司B / 公司C`,下面写 `(过去24h无相关新闻。)`
- 每条新闻第一行是加粗标题(公司名:日期,一句话事件)
- 详细内容分 2-3 段,每段空行分隔,总计 6-8 句话(约 250-320 字)
- 加粗重点词汇:日期、产品名、地名、关键数字、核心功能等事实元素
- **原始发布日期**:YYYY-MM-DD 是必填项(从源页面抓取的真实日期,不是今天的日期)
  - 如果**原始发布日期**不在 24 小时窗口内,这条不应该出现在 daily 文件里。这是自检规则。
- 源链接用 markdown 链接格式

### Reddit 社区热帖（2026-12-10 停用）

Reddit 于 2026-11 中旬整体关闭 RSS（含登录用户的私人 RSS），`competitors.md` 已删除 3 个 Reddit 源，日报不再有 `## 社区热帖 (Reddit)` 区块。不是 IP 被封，换住宅 IP、登录读取都实测无效，不要再尝试恢复。原来靠 Reddit 拿到的乘客 / 路人一手信息，现由 X 个人博主区的 @robotaxitracker、@niccruzpatane（及原有 @SawyerMerritt）补一部分；X 上的目击、异常行驶帖按普通条目写进对应公司，来源写 X 帖链接。

---

## Phase 2:国内组

执行步骤和 Phase 1 对称,差别:

### 步骤 2.1:Python 召回（国内公司）

- 执行命令:
  - `! python scripts/python_rss_fetch.py --group china --date YYYY-MM-DD --output data/tmp/raw_news_china.json`
- 脚本会读取 `competitors.md` 的国内公司清单与 `## 搜索关键词`
- 抓取规则(基于 Google News RSS):
  - 重点公司(⭐):中英双语各抓,每语种最多 10 条
  - 普通公司:默认中文抓取,每语种最多 5 条(必要时补英文)
- 仅保留时间窗口内新闻并输出标准化 JSON

### 步骤 2.2:Claude 直接读 JSON、去重总结并写入国内 section

- 读取 `data/tmp/raw_news_china.json`
- Claude 直接对 JSON 做去重 + 结构化总结,**无需调用外部 API**:
  - URL 归一化去重 + 标题/摘要语义去重
  - 同一事件保留主来源 + 辅助来源
  - 按公司维度整理后,与 Phase 1 相同的格式**直接追加写入** `data/daily/YYYY-MM-DD.md` 的国内 section
- 无中间产物文件

**⚠️ 同 Phase 1：写入前对每条新闻核查真实发布日期（规则同步骤 1.2）**

国内媒体 URL 常见日期格式补充：
- `autohome.com.cn/info/XXXXXXXX`（无日期，需从摘要判断）
- `mp.weixin.qq.com/s/...`（无日期，从标题或摘要找）
- `36kr.com/p/XXXXXXXXXX`（无日期）
- `cls.cn/detail/XXXXXXX`（无日期，从内容找）
- `sina.com.cn/.../YYYY-MM-DD/...`（有日期）

对于**无法从 URL 提取日期**的国内媒体链接（微信公众号、汽车之家车家号等），必须从摘要文本中找到文章提到的日期，与 `pubDate` 对比。若摘要中提到的事件发生时间比今天早超过 7 天，大概率是旧文重推，**丢弃**。

---

## 最终文件结构

完整的 daily 文件应该长这样:

```markdown
# Robotaxi Daily YYYY-MM-DD

> 覆盖窗口:前一日 09:00 ~ 当日 09:00(北京时间)
> 运行模式:默认(Phase 1 + Phase 2) / 仅国外组 / 仅国内组

## 国外 L4
...

## 国外出行平台
...

## 国外 OEM / Tier1 / 自动驾驶技术公司
...

---

## 国内 L4
...

## 国内出行平台
...

## 国内新势力 / 传统 OEM
...

## 国内智驾方案商
...

## 国内华为系 / 互联网大厂
...

---

## ⚠️ 抓取失败列表
(如果有公司抓取失败,列在这里)
- Company A : timeout / parse error
- ...

## 📊 本次运行统计
- 模式:默认 / 仅国外组 / 仅国内组
- Phase 1 耗时:X 分钟
- Phase 2 耗时:Y 分钟
- 总公司抓取次数:N
- 抓到新闻数:X 条(国外 A + 国内 B)
- 去重后新闻数:Y 条
- 评级分布:⭐⭐⭐ x 条,⭐⭐ x 条,⭐ x 条
```

---

## 失败与恢复

### 中途中断
- 如果 Phase 1 完成后中断(比如额度限制),下次用户可以说"只跑国内组"补跑 Phase 2
- 写入时**不要覆盖已有的国外 section**,只追加国内 section

### Fetch 失败容忍
- 单个 URL fetch 失败:记录,继续
- 连续 3 个 URL fetch 失败:提示用户网络可能有问题,询问是否继续
- 同一个公司连续 3 天抓取失败:在日志中明确提示 "必要时启用 archive/legacy-fetch/sources.md 做应急补漏"

### Twitter Auth Token 失效检测
读取 JSON 后，检查 `errors` 列表中是否含有 `TWITTER_AUTH_EXPIRED` 字样：
- **有**：在 daily 文件末尾 ⚠️ 区域用醒目格式提示：
  ```
  ⚠️ **[紧急] Twitter Auth Token 已失效！**
  请在本机终端运行 `scripts/set_twitter_token.sh` 更新 `TWITTER_AUTH_TOKEN`（本地 RSSHub，2026-10-19 起替代 Railway）。
  步骤：DevTools → Application → Cookies → x.com → 复制 auth_token 的 Value。
  ```
- **无**：正常继续，无需提示

### 搜索结果不足
- 如果某家公司搜索返回 0 结果,不要重试,直接标记为"无相关新闻"
- 如果搜索返回结果但日期都不在窗口内,同样标记"无相关新闻"

---

## Phase 3:自动发布到网页（自动执行）

Phase 2 完成后,**不等用户说话**,直接按 `workflows/daily-publish.md` 的流程执行发布。

执行完成后,统一向用户报告 Phase 1 + Phase 2 + Phase 3 的结果。

**Daily 与 Weekly 职责划分**:
- Daily（Phase 3 / daily-publish）:**全量**发布到网页，**不按 rating 过滤**。低评级条目被跳过会导致它在选稿 UI 里根本不出现
- Weekly（weekly-report）:按网页选稿 UI 保存到 `docs/data/selections.json` 的选择生成周报
- 两者互不覆盖

---

## Phase 4：专题追踪（自动执行；2026-12-10 起原 Phase 4 / 4b 并入）

Phase 3 完成后**立即执行**，无需用户手动触发。用于用户指定要**长期盯住的一个具体问题或对象**，而不是日报的常规公司新闻：日报按公司和「自动驾驶」关键词召回，这类问题的新闻常常不含公司名，也不含自动驾驶字样，会在主召回和 Track C 的主题关键词过滤里被丢掉。实测 2026-12-08 晚点《芯片管制收紧，汽车智驾可能成为第一批受害者》、CnEVPost《TSMC, Samsung reportedly halt some Chinese automotive chip projects》都没进 12/08–12/10 的日报。

### 机制：一个专题 = 一个台账文件

`data/topics/<id>.json`，字段含义写在文件自己的 `_schema` 里：

| 字段 | 作用 | 谁维护 |
|---|---|---|
| `core_question` / `answer_options` | 这个专题要回答的那一个问题，以及可能的几种答案 | 用户提出，建专题时写好 |
| `signals` | 每条进展归入哪类信号（如 放行 / 收紧 / 排队 / 替代 / 背景） | 建专题时写好 |
| `recall` | 召回配置：中英文检索式、专题自带订阅源、`match_groups`（每组至少命中一个词，组间为「且」） | 建专题时写好，漏召回时补词 |
| `watchlist` / `watchlist_columns` | 重点对象状态表（BIS 专题是各家芯片审批状态，Bolt 专题是各个合作的技术方）；`watchlist_columns` 决定网页显示哪几列 | **每天按新进展更新** |
| `timeline` | 已核实的关键节点 | **每天追加** |
| `assessment` | 对核心问题的当前判断（倾向、置信度、依据、接下来盯什么） | **出现新信号才改**，改前把旧判断追加进 `assessment.history` |
| `seen` | 去重台账，按 url | **每天追加** |
| `updates` | **网页「每日精选」当天顶部的「🔎 专题追踪」提示**：`{date（日报日期）, summary, signal, url, judgment_changed}` | **只在当天有新进展时追加一条**，没有进展不写（网页就不显示） |
| `kind` / `freshness_days` | `question`（有核心问题和判断）、`monitor`（只收录，如访谈）或 `event`（跟踪单一事件的后续报道：`watchlist` 是待解答问题清单，有答案就把 `status` 改为 `answered`；全部回答或到 `review_by` 日期后把 `active` 改为 false）；只提醒距今多少天内发布的 | 建专题时写好 |

当前专题（新增专题照这个表登记）：

| id | 专题 | 核心问题 | 建立 |
|---|---|---|---|
| `uber-ceo-interviews` | Uber CEO 访谈（monitor） | Dara Khosrowshahi 最近的访谈里对自动驾驶 / Robotaxi 说了什么 | 2026-08（原 Phase 4，12-10 迁入） |
| `bolt-av` | Bolt 自动驾驶：L4 技术由谁提供 | Bolt 欧洲合作的 L4 技术由谁提供，小马智行与 NVIDIA 路线哪条占上风 | 2026-09（原 Phase 4b，12-10 迁入） |
| `cybercab-nhtsa` | Cybercab 合规与 NHTSA 审查 | 无方向盘、无踏板的 Cybercab 能否不走 Part 555 豁免就合规规模化，NHTSA 审查怎么收场 | 2026-12-10 |
| `event-cybercab-roundrock` | 事件跟踪：Cybercab 朗德罗克撞护栏（kind=event） | 事故原因、责任、服务恢复、NHTSA 与上高速计划的影响 | 2026-12-18 |
| `event-deleon-springs` | 事件跟踪：佛州 De Leon Springs 致 12 岁男孩死亡事故（kind=event） | Autopilot 还是 FSD、系统撞前行为、FHP 结论、诉讼 | 2026-12-18 |
| `bis-auto-chips` | BIS 芯片管制 × 智驾芯片供给 | 台积电/三星代工的先进制程智驾芯片，是正常申报就能拿到（时间问题），还是很难拿到 | 2026-12-10 |

每个专题有自己的检索、核实和判定细则，写在本节末尾的「专题细则」里；通用步骤对所有专题都适用。

### 步骤

**1. 召回**（与 Phase 1/2 的抓取分开跑，放在主召回之后，减少对 Google News 的集中请求）：

```bash
python scripts/fetch_topics.py --date YYYY-MM-DD
```

输出 `data/tmp/raw_topics.json`，每个专题一组候选，三路来源：专题自带的 Google News 检索式、专题自带订阅源（如 Federal Register 的 BIS 文件 RSS）、复扫 `## 行业媒体 RSS` 里的综合媒体源（不含 X 账号）。`already_seen=true` 的直接跳过。命令行会打印每个专题的候选数和错误；Google News 被限流（429/503）时召回会偏少，在运行统计里注明。

**2. 补搜**：脚本只覆盖 RSS。每个专题再按「专题细则」里的检索词用 WebSearch 补搜（没有细则的按 `recall.google_news` 搜 2–3 组，限近 `freshness_days` 天），补晚点、36氪、财新、YouTube、播客这类没有 RSS 的源。

**3. 核实与归类**：和日报同一套标准——打开原文核实发布日期，转载以最早原始发布为准；能找到官方原文（Federal Register、BIS、公司公告）的，优先用官方原文并标 `verified: official`。每条归入一类 `signals`。同一事件多家报道只记一条，其余写进 `note`。

**4. 更新台账**（一律用 Python `json.load` / `json.dump`）：
- 新进展追加进 `seen`、关键节点追加进 `timeline`
- 涉及 `watchlist` 里的对象（某款芯片拿到 CCATS、某家公司称库存还够几个月）→ 更新对应行的 `status`、`as_of`、`basis`、`url`；出现新对象就新增一行
- **当天有新进展 → 在 `updates` 追加一条**，`date` 写日报日期（不是事件日期），`summary` 一句话写清发生了什么、谁说的、几月几日；判断变了就 `judgment_changed: true` 并在 summary 里写明「判断由 x 改为 y」。每个专题每天最多一条（多条进展合并成一句）。用户每天看每日精选顶部的这块提示，有提示才会点进专题页
- **只有出现会改变判断的新信号**（如首个公开拒批、代工厂恢复交付、新规则）才改 `assessment`：先把旧的 `{as_of, lean, confidence, summary}` 追加进 `assessment.history`，再写新判断。普通的重复报道、评论稿不改判断

**5. 发布到网页**：

```bash
python scripts/build_topics_data.py
```

生成 `docs/data/topics.json`，网页「专题追踪」tab 读它（核心问题、当前判断、状态表、时间线、最近报道）。与 daily.json 一起提交。

**6. 与日报的关系**：专题里**本身就是行业新闻**的事件（新规则发布、代工厂暂停或恢复、某公司芯片获批或被拒、车企换平台），同时按常规标准写进日报：公司字段写涉及的公司，没有具体公司的写「行业」；评级照常；该条在 `seen` 里标 `in_daily: true`。只是评论、解读、旧闻重提的，只进台账不进日报。

### 结束动作里怎么写

有新进展：每个专题单独成块，放在新闻汇总之后、DMV 之前（访谈、Bolt 的区块格式见各自细则）：

```markdown
## 🔎 专题追踪：BIS 芯片管制 × 智驾芯片供给（2 条新进展）

- [放行] 12月9日，xx 称 xx 芯片已取得 CCATS（已核实：公司公告）——已收进日报
- [排队] 12月9日，xx 报道 BIS 审批平均需 xx 个月（媒体报道）
- **判断**：未变（分化，置信度中低）／ 由「分化」改为「时间问题」，原因：……
```

无新进展：一行带过「专题追踪：无新进展（召回 N 条，均为已收录或评论稿）」。台账和 topics.json 没变化就不改文件。

### 新增 / 暂停专题

- 用户说「单独关注 xx 问题」→ 和用户确认核心问题的表述，然后复制一个现有台账改：`id`、`title`、`core_question`、`answer_options`、`signals`、`recall`，`watchlist` / `timeline` / `seen` 用当下能核实的资料填初稿；在上面的专题表里登记一行
- 建好后先回看一周试跑：`python scripts/fetch_topics.py --topic <id> --lookback-days 7`，看候选是否对题，误报多就收紧 `match_groups`，漏报就补检索式
- 暂停：把 `active` 改成 `false`（台账保留，网页显示「已暂停」）

### 专题细则：`uber-ceo-interviews`（Uber CEO 访谈，原 Phase 4）


#### 目标

搜索 Uber CEO Dara Khosrowshahi 近期的对外访谈。

这个提醒不写进 `data/daily/YYYY-MM-DD.md`：它不是当日新闻，也不进周报。访谈记录在台账 `seen` 里，网页「专题追踪」tab 可见。

#### 平台覆盖（都要查，不只是 YouTube）

| 平台 | 查法 |
|---|---|
| YouTube | `site:youtube.com "Dara Khosrowshahi"` + WebSearch |
| Spotify | `site:open.spotify.com "Dara Khosrowshahi"` |
| Apple Podcasts | `site:podcasts.apple.com "Dara Khosrowshahi"` |
| 媒体专访 / Transcript | 关键词搜索，见下 |
| 现场活动 / 大会 | 关键词搜索，见下 |

#### 搜索关键词（轮流尝试，至少用前三组）

1. `"Dara Khosrowshahi" interview 2026`
2. `"Uber CEO" podcast interview 2026`
3. `"Dara Khosrowshahi" site:open.spotify.com OR site:podcasts.apple.com`
4. `Dara Khosrowshahi podcast OR talk OR conversation`

#### 去重：查台账，只提醒没提醒过的

读 `data/topics/uber-ceo-interviews.json`：

- `seen` 数组里**已有相同 `url`** 的 → **跳过，不再提醒**（否则同一期访谈会天天弹）
- 不在里面的 → 走下面的日期核实；确认是新访谈后**提醒用户，并把它追加进 `seen`**

追加时用 Python 写入（同 daily.json 的理由，避免手拼 JSON 出转义错）：

```python
import json, datetime
p = "data/topics/uber-ceo-interviews.json"
d = json.load(open(p, encoding="utf-8"))
d["seen"].append({
    "url": "...", "title": "...", "platform": "YouTube",
    "published_at": "2026-08-28", "signal": "interview", "in_daily": False,
    "first_seen": datetime.date.today().isoformat(),
})
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
```

#### ⚠️ 强制日期核实（绝不跳过）

搜索结果只是线索，**不能依靠搜索摘要或页面框架时间来判断内容是否在 14 天内**。每条候选结果必须执行以下步骤：

**YouTube 视频：**
- 必须用 WebFetch 打开该 YouTube 页面（或用 WebSearch 搜索该视频标题），确认视频标题下方显示的**上传日期**（如 "3 days ago"、"Jun 25, 2026"）
- 不能以搜索摘要里出现"2026"就认为是新内容

**Podcast 单集：**
- 必须打开该 Podcast 单集页面（节目官网、Spotify、Apple Podcasts 等），确认单集本身的**发布日期**
- 不能以所在节目仍在更新为由认为该集是新的

**现场活动 / 大会（如 Aspen Ideas、TED、DealBook 等）：**
- 必须找到**该场次**的具体日期（不是大活动的整体时间范围）
- 若找不到场次具体日期，**不能标记为新内容**

**文字采访 / Transcript：**
- 必须从文章页面确认文章发布日期（通常显示在标题下方或文末）
- 不能以文章 URL 中出现当年年份就认为是近期

**核实失败的处理：**
- 无法确认具体发布日期 → 不写入提醒，不提示用户
- 可以确认日期但超过 14 天 → 不写入提醒，不提示用户

#### 判断是否有新内容

仅当**经过上述核实、确认发布日期距今 ≤ 14 天**后，才算有新访谈。同时满足：

- 跳过：新闻报道、公司公告、二手引用、公司 PR 稿
- 保留以下任意形式：
  - YouTube 视频、Podcast 单集、现场演讲录像
  - 文字采访（媒体记者对话形式，如 The Verge、Semafor、Bloomberg 等）
  - 音频/视频访谈配套发布的 Transcript 文本（通常在节目官网或 Substack）

#### 有新访谈时

**不写进 daily 文件**。改为两件事：

1. 追加进 `data/topics/uber-ceo-interviews.json` 的 `seen`（去重台账，见上）
2. 在最终回复里**单独成一块**告诉用户：

```markdown
## 🎙️ Uber CEO 访谈提醒（1 条新内容）

- **节目/平台**：Decoder with Nilay Patel（YouTube）
- **发布日期**：2026-08-28（已核实：视频页显示 "4 days ago"）
- **链接**：[标题](url)
- **时长**：约 52 分钟
- **摘要**：一句话概括访谈主题，例如讨论 Uber Robotaxi 战略、与 Waymo/小马智行的平台合作、未来城市出行。
```

多条就每条一个区块。**日期后面要注明是怎么核实的**（"视频页显示 4 days ago"、"单集页标注 Aug 28, 2026"），便于用户判断可信度。

#### 无新访谈时

不提示，不改台账。结束动作里用一行带过即可。

### 专题细则：`bolt-av`（Bolt 自动驾驶，原 Phase 4b）


#### 目标

每天看一次 Bolt（欧洲网约车平台）的自动驾驶进展，**重点是 Bolt Autonomous Driving Solutions（官网简称 Bolt AD Solutions）这个部门的动作**：新合作、新城市测试或运营、牌照、人事、车队规模、融资与投入。

**每条都要回答同一个核心问题：这个合作里，L4 技术到底是谁提供的？** 分四类：

| 类型 | 含义 | 例子 |
|---|---|---|
| `bolt_inhouse` | Bolt 自研（可以建在第三方平台之上） | NVIDIA 合作（GTC 2026）：Bolt 基于 Hyperion 与 Alpamayo 基础模型自训驾驶策略 |
| `oem` | 整车厂提供 | 目前没有明确案例 |
| `l4_player` | 第三方 L4 技术公司提供 | 小马智行（2025-11 签约，2026-06 起卢森堡测试） |
| `unknown` | 原文未说明 | Stellantis（2025-12）；Lucid（2026-09，Lucid 与 Bolt 都可能是驾驶软件方，原文未说明） |

**判定只按原文写明的来**。原文没写清谁提供驾驶软件，就标 `unknown`，不能因为「某车企和某 L4 公司另有合作」就推断。**NVIDIA Hyperion 这类参考架构只是算力与传感器，不等于提供驾驶软件**，要分开写。

#### 为什么单独跟

Bolt 不在 `competitors.md` 的公司清单里，Phase 1 抓不到它（X 账号 @boltapp 在过滤区，只有含自动驾驶关键词的帖子能进主召回）。而它同时在押两条路线：第三方 L4 公司（小马智行），和基于 NVIDIA 平台自建技术栈（Hyperion + Alpamayo）；Lucid 合作的驾驶软件归属尚未明确。哪条路线占上风，决定了欧洲 Robotaxi 的技术供应格局，也关系到国内 L4 公司的出海空间。

#### 搜索关键词（轮流尝试，至少用前四组）

1. `Bolt autonomous OR robotaxi OR driverless`（限近 7 天）
2. `"Bolt AD Solutions" OR "Bolt Autonomous Driving Solutions"`
3. `"Jevgeni Kabanov" autonomous`（Bolt 总裁、自动驾驶负责人）
4. `Bolt robotaxi Pony.ai OR Stellantis OR Lucid`
5. `Bolt 自动驾驶` / `Bolt Robotaxi`（中文报道，常带小马智行角度）
6. Bolt 官网部门页 https://bolt.eu/en/company/autonomous-solutions/ （看是否新增合作方、城市、负责人）

注意同名干扰：**Bolt 也是电动滑板车、支付公司（Bolt Financial）和雪佛兰车型（Chevy Bolt）的名字**，标题只有「Bolt」而正文与出行平台无关的要排除。

#### 去重：查台账，只提醒没提醒过的

读 `data/topics/bolt-av.json`：

- `seen` 里**已有相同 `url`** → 跳过
- 不在里面 → 打开原文核实发布日期，**只报距今 ≤ 7 天**的；确认后提醒用户并追加进 `seen`
- 同一事件多家媒体报道，只追加一条主来源，其余写进该条的 `note`

**`watchlist`（即原 `partnerships`）也要维护**（这是这个专题的核心产物）：

- 出现**新合作** → 新增一条，填 `vehicle_provider`、`l4_tech_provider`、`l4_provider_type`、`l4_basis`、`bolt_role`、`scale`、`cities`、`status`、`sources`
- 已有合作**口径变化**（例如 Lucid 合作后来披露引入了第三方 L4 软件公司、某合作从测试进入收费运营、新增城市）→ 更新对应字段，并在 `l4_basis` 里写清是哪天、哪篇原文披露的
- `profile`（原 `unit`）里的负责人、服务、城市有变化 → 更新并改 `last_verified`
- 新合作或口径变化同时追加一条 `timeline`；技术路线格局变了（如某个未披露项目确认用小马或 NVIDIA）才改 `assessment`

写入一律用 Python `json.load` / `json.dump`（同 daily.json 的理由，避免手拼 JSON 出转义错）。

#### ⚠️ 强制日期核实

同 Uber 细则：搜索摘要里出现「2026」不算数，必须打开原文确认发布日期；确认不了就不报。转载稿以最早原始发布日期为准。

#### 有新进展时

在最终回复里**单独成一块**：

```markdown
## 🟢 Bolt 自动驾驶进展（1 条新内容）

- **日期**：2026-09-17（已核实：Lucid 投资者关系页新闻稿标注日期）
- **事件**：Bolt 与 Lucid 合作，在欧洲部署至少 25,000 辆 L4 车
- **L4 技术提供方**：未明确——Lucid 新闻稿称 Lucid Technologies 整合其自动驾驶能力，但 Bolt 同时在用同一套 NVIDIA Hyperion 自建技术栈，量产车上的驾驶软件归属原文未说明
- **车辆提供方**：Lucid（中型车平台）
- **Bolt 的角色**：Bolt AD Solutions 定义需求、拥有并运营车队、建设基础设施与城市合作
- **链接**：[标题](url)
```

**当 `watchlist` 有新增或变化时**，在区块末尾附一张当前合作格局表（合作方 / 车辆 / L4 技术 / 类型 / 状态），让用户一眼看到技术供应格局有没有变。

**与 daily 的关系**：专题提醒本身不写 daily 文件。但如果当天是**可核实的重大事件**（新合作、新城市测试或运营、牌照），它同时也是新闻，应在 daily 的「国外出行平台」section 正常收录一条（评级按常规标准），并在区块里注明「已收录进 daily」、`seen` 里标 `in_daily: true`，避免两边说法不一致。

#### 无新进展时

不提示，不改台账。结束动作里用一行带过。

### 专题细则：`cybercab-nhtsa`（Cybercab 合规与 NHTSA 审查）

- **状态表每行一个监管程序或规则**：审计问询 AQ26002、特别命令（Part 512 保密裁定）、缺陷申请 DP26010（约 2027-01-21 前须决定）、FMVSS 135 / 108 等修订、Part 555 豁免。程序有新动作就更新对应行；出现新程序（正式调查 PE/EA、召回）新增一行
- **官方原文优先**：NHTSA 新闻稿、Federal Register（NHTSA 文件 RSS 已在召回里）、NHTSA 调查档案（nhtsa.gov 档案页常 403，打不开就用 Electrek 等转述并标 `media`）
- **部署类信号**（新城市、个人销售交付、上高速）只在改变规模或性质时记 `timeline`，普通扩区留在日报
- **补搜**：`Cybercab NHTSA`、`Cybercab FMVSS`、`NHTSA automated vehicles final rule`、`Cybercab recall`；Electrek、The Verge、Reuters 是这条线最快的英文源

### 专题细则：`bis-auto-chips`（BIS 芯片管制 × 智驾芯片供给）

- **核心判断框架**：规则层面看三件事——芯片性能是否超过 3A090 门槛（TPP 4800，约合单颗 INT8 600 TOPS）；拿到的是分类裁定（CCATS，认定不属于管制品）还是许可；许可审查是个案审查（TPP<21,000 且带宽<6,500 GB/s 的对华申请）还是推定拒绝。实务层面看排队时长与库存能撑多久
- **官方原文优先**：Federal Register（BIS 文件 RSS 已在召回里）、BIS 新闻稿；公司口径以公告、财报电话会、高管本人微博为准，媒体转述标 `media`
- **补搜**：`BIS 芯片 管制 汽车`、`台积电 车规芯片 暂停`、`CCATS 芯片`、`出口管制 智驾芯片`；英文 `TSMC China automotive chip export license`、`foundry due diligence rule China`
- **watchlist 每行一款芯片**：状态只写原文说法（已获 CCATS / 审查近收尾 / 未披露），带上 `as_of` 和依据
- 晚点、36氪 等有付费墙或无 RSS 的源，召回脚本抓不到，必须靠补搜

---

## Phase 4b：股价追踪（自动执行，2026-12-14 新增）

Phase 4 完成后执行。**每天都做、每天都在网页「每日精选」当天顶部显示**（用户要求每天提醒），不写进 daily md、不进选稿。

### 跟踪哪些
`data/stocks/watchlist.json`：Uber（UBER）、Lyft（LYFT）、小马智行（PONY + 2026.HK）、文远知行（WRD + 0800.HK）。对照指数：Uber、Lyft 用纳指，PONY、WRD 用中概互联网 ETF（KWEB），港股用恒指。

### 步骤

```bash
python scripts/fetch_stocks.py fetch --date YYYY-MM-DD   # 日报日期
```

脚本取每只股票**最近一个已收盘交易日**（JST 10:30 跑时美股是前一晚、港股是前一个交易日；当天盘中的港股 K 线自动丢弃），算单日涨跌、5 日涨跌、相对对照指数的超额、成交量 / 20 日均量，写 `data/stocks/YYYY-MM-DD.json`。周末、节假日拿到的交易日和上一份相同，标「休市」，不重复要求归因。

**任一条件满足 → 标 `needs_attribution`（⚠️）**，阈值在 watchlist.json：单日 ±5%；相对对照指数超额 ±4 个百分点；5 日 ±15%；成交量 ≥ 20 日均量 2.5 倍。

### 归因（只对 ⚠️ 的股票做）
1. 先看是不是板块 / 大盘行情：对照指数同向大涨大跌、同类股（PONY 与 WRD、UBER 与 LYFT）同向 → 归「板块/宏观」，写明指数涨跌
2. 再查公司层面：财报与业绩指引、公告（SEC 8-K / 港交所公告）、新合作 / 新城市 / 牌照、融资增发配售、解禁、评级调整、做空报告、高管变动、监管调查、事故
3. 再查关联事件：Tesla / Waymo 的重大 Robotaxi 消息常带动小马、文远；中概政策、中美关系
4. 检索：WebSearch `"<公司英文名> stock <月 日>"`、`"<公司> 股价 <月日> 涨/跌 原因"`、`美股异动 <公司>`、`港股异动 <公司>`；新浪美股热点小时报、智通财经、富途、Investing.com 的逐日异动稿最有用
5. 写回 `<date>.json` 对应行的 `attribution`（Python json.load/dump）：

```json
{"summary": "一两句话：主要原因 + 证据（指数涨跌、公告、新闻）", "category": "公司消息 / 板块/宏观 / 关联事件 / 资金面 / 未找到明确原因",
 "confidence": "高 / 中 / 低", "sources": [{"title": "...", "url": "..."}], "written_at": "YYYY-MM-DD"}
```

**找不到原因就写「未找到明确原因」+ 置信度低，不要编**。只有板块数据、没有个股消息时，就写「随板块」，不要硬套某条新闻。

6. 生成网页数据：`python scripts/fetch_stocks.py build`（→ `docs/data/stocks.json`，随当日提交）

### 周度 / 半月 / 月度回顾（2026-12-14 用户要求）

**周一、每月 1 号、16 号**在日常步骤之后多做一步：

```bash
python scripts/fetch_stocks.py period --date YYYY-MM-DD
```

| 哪天 | 出什么 | 区间 |
|---|---|---|
| 周一 | 周度回顾 | 上周一至上周日 |
| 16 号 | 半月回顾 | 本月 1–15 日 |
| 1 号 | 半月回顾 + 月度回顾 | 上月 16 日–月底；上月整月 |

脚本写 `data/stocks/periods/<date>-<week|half|month>.json`：每只股票的区间涨跌、对照指数涨跌、超额、区间最高最低、最好 / 最差一天，并带上区间内日报已写的归因。**Claude 再写 `summary`**（Python json.load/dump）：

```json
{"text": "3–5 句：这段时间整体怎么走、主要驱动是什么（评级、财报、关联事件、板块），各家相对对照指数强弱",
 "drivers": [{"symbols": ["UBER","LYFT"], "text": "一句话驱动", "category": "评级调整 / 公司消息 / 板块/宏观 / 关联事件 / 未找到明确原因", "url": "..."}],
 "confidence": "高 / 中 / 低（可分股票写）", "written_at": "YYYY-MM-DD"}
```

区间里没有日报归因的大波动（比如单日跌 6% 那天还没有这个模块），回顾时补查原因。然后 `python scripts/fetch_stocks.py build`。网页「每日精选」当天顶部会单独显示「📊 股价周度 / 半月 / 月度回顾」，结束动作里也单独成块（3–5 行）。

### 与日报的关系
股价本身不写进 daily md。归因时发现的**公司层面新消息**（公告、财报、合作）如果是自动驾驶相关的新闻、且日报还没收，按常规标准写进日报对应公司。

### 结束动作里怎么写
一行：`股价追踪：UBER +x.x% / LYFT … / PONY … / WRD …；⚠️ PONY +6.3%（随中概板块，置信度中）`。无 ⚠️ 就写「无异常波动」。

---

## Phase 5：德州 DMV 车队登记追踪（自动执行）

Phase 4b 完成后执行一条命令即可：

```bash
python scripts/track_tx_av_registrations.py
```

### 这是什么

德州要求自动驾驶运营方在 TxMCCS 系统**逐辆登记**车辆（含 VIN）。这是目前**唯一公开、逐车、官方**的各家车队规模数据源——媒体几乎不报道车队数量变化，但它是判断扩张节奏最直接的指标，而且**可以横向对比各家**。

数据源（页面是 JS 渲染的，脚本直接打底层 API，无需认证）：
- 车辆：`https://txmccs.txdmv.gov/api/TruckStop/companies/<id>/automated-motor-vehicles`
- 找新公司：`https://txmccs.txdmv.gov/api/TruckStop/companies?searchValue=<名字>&searchType=company_name`，取 `businessEntityId` 填进脚本的 `COMPANIES`
- ⚠️ 非 AV 公司该端点返回**空数组而不是 404**，所以判据是「车辆数 > 0」

**基线（2026-09-03，共 12 家 / 2,111 辆）**：

| 公司 | 总数 | 车型分布 |
|---|---:|---|
| Waymo | 988 | I-PACE 767 / **RT 221** |
| Tesla Robotaxi | 420 | Model Y 375 / **Cybercab 45** |
| Avride | 344 | Ioniq 5 344 |
| Aurora | 91 | 579 41 / LT62F 29 / VNL 21 |
| Gatik AI | 64 | FTR 45 / FVR 19 |
| Nuro | 47 | Gravity 26 / Prius 21 |
| Zoox | 44 | Highlander 39 / **Zoox 5** |
| Kodiak Robotics | 33 | T680 24 / 567 9 |
| Torc Robotics | 32 | RA Cascadia 28 / Cascadia 4 |
| May Mobility | 22 | Sienna 22 |
| Waabi Logistics | 13 | 579 10 / VNL 3 |
| Bot Auto TX | 13 | Cascadia 13 |

注意 Waymo 的 **RT**、Zoox 的 **Zoox**、Tesla 的 **Cybercab** 都是各自的**专用车型**，与改装量产车（I-PACE / Highlander / Model Y）分开计数——**专用车型占比的变化是路线成熟度的直接信号**。

脚本末尾会打印一张按规模排序的汇总表（含当日净变化），直接照它播报即可。

### 播报规则

| 情况 | 怎么做 |
|---|---|
| 有增减 | **每天合成一条写进 daily 文件**，展示全部已追踪玩家的登记数、基线与增减。单日 +50 辆以上或**新车型首次出现** → ⭐⭐⭐；一般增减 → ⭐⭐。零净变化但 VIN 替换时仍写明新增和移除 |
| 无变化 | **仍写 daily，评 ⭐**，合并展示全部已追踪玩家；只有数量与 VIN 集合均无变化才这样表述。2026-10-10 用户明确要求以后 DMV 每天都推送 |
| 抓取失败 | 脚本会显式报错并**拒绝写入那一家**（抓取失败 ≠ 车队清零），其余公司照常继续。日报汇总明确缺项和最近成功基线；不能将旧快照或缺项写成当天零辆、无变化或完整成功。在结束动作里提示 |

### 展示位置：永远放在最后（2026-10-23）

**2026-10-23 用户要求：DMV 汇总一律放在当天所有新闻之后展示**，不能按星级混进前面的新闻中间。日报文件里 `## 德州 DMV 车队登记` section 固定放在全部新闻 section 之后、`## 📊 本次运行统计` 之前；网页每日精选与选稿侧栏由 `docs/index.html` 的 `isDmvItem()` 固定排到当天最后；每日汇报（结束动作）里 DMV 那一行也放在全部新闻条目之后。

### ⚠️ 读结果前必须先核对快照日期（2026-09-13 加入）

**「零变化」和「根本没抓到」在总数上完全无法区分。** 2026-09-10 至 09-13 脚本连续四天崩溃、一家都没写入，但读出来的总数与 9/09 旧快照一模一样，被连续播报成「12 家零变化、Cybercab 连续 N 天停在 45 辆」。9/13 修复后实测 **Cybercab 已是 49 辆（+4）**。

每次运行后按这个顺序检查，任何一步不通过都**不得播报任何数字**：

1. **快照日期**：`history[-1]['date']` 必须等于今天。不等于 = 抓取失败
2. **文件修改时间**：`data/tx_av_registrations.json` 的 mtime 应为今天
3. **真实退出码**：后台运行**不要接 `| tail`**——管道会让 shell 返回 `tail` 的退出码 0，吞掉 Python 的非零退出码
4. **连续 ≥3 天零变化**：主动怀疑，回头核对 1、2 两项

当时的崩溃原因：`except` 块里打印 `❌` 在 Windows GBK 控制台抛 `UnicodeEncodeError`，该异常发生在异常处理内部，绕过了 `failures` 记账直接终止脚本。已在 `main()` 开头把 stdout/stderr 重设为 utf-8 修复。


**为什么这条要写进 daily 而 Phase 4 / 6 的提醒不写**：车队数量变化是当日发生的、可核实的行业事实，属于新闻；而访谈提醒和源健康告警是流程元信息。

### 注意

- 脚本**幂等**：同一天重复跑不会重复计数，但会在 history 里追加一条
- 只保留最新一份完整 VIN 集合用于比对，历史里只记数量与当日增减 VIN，文件不会随天数线性膨胀
- 单家抓取失败**不影响其余公司**，失败的会在末尾单独列出
- **每季度跑一次普查**发现新运营方（新公司拿到 AV 授权不会有任何通知）：

```bash
python scripts/track_tx_av_registrations.py --discover
```

  它会扫约 30 个检索词、上百家公司，只报**尚未在 `COMPANIES` 里、且确实有车辆登记**的，
  并直接打印可粘贴的配置行。2026-09-03 首次普查扫了 175 家，确认当前 12 家已覆盖完整。

---

## Phase 6：抓取源健康告警（自动执行）

Phase 5 完成后执行（本流程最后一步）。目的：**抓取源静默失效是最危险的故障** —— 凭证过期、路由下线、被封 IP，这些都不会报错，只会让某个源"今天恰好没新闻"，可能几周没人发现。

### 数据来源

脚本已经在输出 JSON 的**顶层 `health` 字段**里做好了分级，直接读，不要自己重新解析 `errors`：

```json
{
  "health": {
    "ok": false,
    "alerts": [
      { "level": "critical", "type": "TWITTER_AUTH_EXPIRED", "count": 22,
        "what": "X(Twitter) 抓取凭证已失效…", "action": "运行 scripts/set_twitter_token.sh …", "sources": ["…"] }
    ],
    "silent_feeds": ["IT之家"],
    "missing_feeds": [],
    "checked_feeds": 45
  }
}
```

命令行末尾也会打印同样的信息（`health=OK` 或 `health=NEEDS_ATTENTION` + 明细）。

### 播报规则

读 Phase 1 和 Phase 2 两份 JSON 的 `health`，**合并后**判断：

| 情况 | 怎么做 |
|---|---|
| 两份都 `ok: true` | 结束动作里一行带过：`抓取源健康：正常（N 个源）`，不展开 |
| 有 `level: critical` | **在最终回复最顶部**用 🚨 单独成块，把 `what` 和 `action` 原样告诉用户。这类问题只有用户能修，压在报告底部等于没说 |
| 只有 `level: warning` | 结束动作里列一行，不单独成块 |
| `silent_feeds` 非空 | 列出来，并说明"请求成功但返回 0 条，疑似上游改版或路由失效，连续 2 天出现就该查了" |
| `missing_feeds` 非空 | 列出来（通常意味着脚本中途异常退出） |

### critical 告警格式

```markdown
🚨 **抓取源故障：需要你处理**

**X(Twitter) 抓取凭证已失效**，22 个 X 源当前抓不到任何内容。
→ 在本机终端运行 `scripts/set_twitter_token.sh`，粘贴新的 `TWITTER_AUTH_TOKEN`（不回显，自动重建本地 RSSHub 并验证）。
   取值：浏览器 DevTools → Application → Cookies → x.com → 复制 auth_token 的 Value
```

### ⚠️ 不要做的事

- **不要因为健康告警就中止发布**。抓到多少发多少，告警是附加信息
- **不要把告警写进 daily 文件**。它不是新闻，会干扰阅读
- **不要自己"猜"某个源是不是坏了**。只播报 `health` 里有的，`raw_counts` 为 0 才算静默，"今天没新闻"不是故障

---

## 结束动作

Phase 1 ~ Phase 6 全部完成后,统一告诉用户。

**顺序很重要**：如果有 `critical` 健康告警，它排在**最前面**，因为那是唯一需要用户动手的事；其余按下面的模板。

```
🚨 （仅当有 critical 告警时，按 Phase 6 的格式放在最顶部）

今日 daily 抓取完成:
- 共 X 条新闻(⭐⭐⭐ x 条 / ⭐⭐ x 条 / ⭐ x 条),写入 data/daily/YYYY-MM-DD.md
- 自动发布:X 条已写入 docs/data/daily.json
- 抓取源健康:正常（N 个源）/ N 个警告,详见上方
- 股价追踪:各家涨跌一行;⚠️ 的写归因与置信度(Phase 4b)
- 专题追踪:每个 active 专题一行（Uber CEO 访谈 / Bolt 自动驾驶 / BIS 芯片管制 …）：无新进展，或见下方单独区块
- 德州车队登记:共 N 辆（Model Y x / Cybercab y），较昨日 +z / 无变化（DMV 永远放在新闻条目之后）

发布网页请运行:git add -A && git commit -m "daily YYYY-MM-DD" && git push

## 🎙️ Uber CEO 访谈提醒（仅当有新内容时，按 Phase 4 专题细则 uber-ceo-interviews 的格式单独成块）

## 🟢 Bolt 自动驾驶进展（仅当有新内容时，按 Phase 4 专题细则 bolt-av 的格式单独成块）

## 🔎 其他专题（仅当有新进展时，按 Phase 4「结束动作里怎么写」单独成块）
```

如果有 fetch 失败,补充提示:"注意:X 个 URL fetch 失败,请检查文件末尾的 ⚠️ 列表"

---

## 定期维护（不是每天，但别忘）

这几件事不在每日流程里，但放着不管会慢慢劣化：

| 事项 | 频率 | 命令 / 做法 |
|------|------|------|
| **滚动 daily 归档** | **已自动**：每天定时任务跑完日报后，daily.json 超过 100 天就执行 | `python scripts/roll_daily_archive.py --apply`（默认保留近 90 天，脚本对条目数做守恒校验，不一致会拒绝写入） |
| **压缩周报图片** | **已自动**：每天定时任务跑完日报后执行；网页粘贴图片时也会先在浏览器里压缩 | `python scripts/compress_weekly_images.py --apply`（长边 ≤1400px、WebP q85；幂等，已合规的跳过） |
| **核查 local_media.json** | 每季度 | 各公司是否有新运营城市；旧站点是否还有效 |
| **复查静默源** | 当 Phase 6 连续 2 天报同一个源 | 手动打开该 feed URL 确认是上游改版还是路由下线 |

**2026-12-21 起这两项由 `scripts/cron_daily_fetch.sh` 的 `run_maintenance` 每天自动做**（此前手动、长期没跑：weekly_overrides.json 涨到 20MB 导致网页保存极慢，daily.json 积到 154 天）。维护结果写在当天的 cron 日志里；推送冲突时自动撤回、次日重试。

**为什么图片压缩要定期做**：网页的粘贴路径仍然是 `FileReader.readAsDataURL`，贴进去的新图还是未压缩 PNG。2026-09-01 时两张图就把 `weekly_overrides.json` 撑到 1.56MB、实际传输 1181KB，占了全站首屏的 61%。
