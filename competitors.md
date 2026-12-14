# Robotaxi Competitor & Keywords

> **维护说明**：这是竞品与关键词唯一维护入口。直接增删行即可。
> 公司维护：每家公司一行，公司名后面可以用括号标注归属（如 `极氪 (吉利)`）。
> 关键词维护：在文末 `## 搜索关键词` 区域维护，全局关键词会拼接到每家公司的查询中。
> 分组顺序就是 daily-fetch 时的搜索顺序，也间接反映重要性优先级（前面的组更受关注）。
> **重点公司**用 `⭐` 标记，daily-fetch 时按每语种最多抓取 10 条；普通公司按每语种最多抓取 5 条。

---

## 国外组

### L4 / Robotaxi 头部
- ⭐ Waymo
- ⭐ Tesla
- ⭐ Zoox
- ⭐ Wayve
- Cruise
- Verne

### 出行平台
- ⭐ Uber
- ⭐ Lyft
- ⭐ Grab

### 美国 OEM
- Rivian
- Lucid
- GM

### 欧洲 / 日韩 OEM
- BMW
- Benz
- Audi
- Volkswagen
- Stellantis

### 自动驾驶技术公司
- Woven Planet (Toyota)
- Motional (Hyundai)
- 42dot (Hyundai)
- MOIA (Volkswagen)
- Tensor
- Aurora Innovation
- May Mobility
- SWM
- Sonnet.ai
- Nuro
- Waabi
- Mobileye
- Aptiv

### 国外 Tier1 / 零部件供应商
- ⭐ NVIDIA
- Bosch
- Continental
- ZF
- TRW
- Denso
- Valeo
- Magna

---

## 国内组

### L4 / Robotaxi 头部
- ⭐ 小马智行 (Pony.ai)
- ⭐ 文远知行 (WeRide)
- ⭐ 萝卜快跑 (Apollo Go / 百度)

### 出行平台
- ⭐ 曹操出行
- ⭐ 哈啰出行
- 高德地图
- 如祺出行
- 享道出行

### 新势力 OEM
- ⭐ 蔚来 (NIO)
- ⭐ 理想 (Li Auto)
- ⭐ 小鹏 (XPeng)
- 小米 (Xiaomi Auto)
- 零跑 (Leapmotor)
- 赛力斯 (Seres)
- 威马

### 传统 OEM 新能源品牌
- 极氪 (吉利)
- 岚图 (东风)
- 极狐 (北汽)
- 智己 (上汽)
- 埃安 (广汽)
- 比亚迪 (BYD)
- 长安
- 一汽
- 长城
- 奇瑞

### 第三方智驾供应商
- ⭐ Momenta
- ⭐ 地平线 (Horizon Robotics)
- ⭐ 轻舟智航
- ⭐ 元戎启行 (DeepRoute)
- 提雅智行
- 纵目科技
- 追势科技
- 智驾科技 MAXIEYE
- 佑驾创新 MINIEYE
- 驭势科技
- 鉴智机器人 (四维图新)

### 主机厂自研智驾
- ⭐ 千里科技 / 迈驰智行 (吉利)
- 毫末智行 (长城)
- 大卓智能 (奇瑞)
- 卓驭科技 (一汽 / 大疆)
- 福瑞泰克 Freetech (吉利)
- 零束科技 (上汽)
- 赛可智能 (上汽)
- 友道智途 (上汽)

### 华为系 / 其他
- ⭐ 鸿蒙智行 (华为)
- ⭐ 引望智能 (华为)
- 商汤绝影 (商汤)

### 互联网 / 平台生态
- 百度
- 字节
- 阿里
- 腾讯
- 美团

---

## 搜索关键词

### 全局中文关键词
- 自动驾驶
- 无人驾驶
- 智驾
- Robotaxi
- 无人出租车
- 自动驾驶出租车
- 智能驾驶
- 城市 NOA
- 端到端
- 智驾大模型
- 车路云一体化
- 高阶智驾
- L2+
- L3
- L4
- 智能网联汽车
- 自动泊车
- OTA
- 无图方案
- 激光雷达

### 全局英文关键词
- autonomous driving
- self-driving
- robotaxi
- driverless
- autonomous vehicle
- FSD
- ADAS
- urban NOA
- end-to-end
- foundation model
- HD map
- mapless
- lidar
- teleoperation
- safety driver
- permit
- deployment
- pilot program
- expansion
- recall

### 可选事件关键词（按需临时开启）
- 融资 / IPO / listing
- partnership / JV
- regulatory approval
- safety incident
- earnings
- software update

---

## 直接订阅 RSS（官方博客 / 新闻室）

> 已验证可用。由 `python_rss_fetch.py` 直接抓取，不经过 Google News，适合公司官方公告类内容。
> 格式：`公司名 | 地区 | 是否重点 | RSS URL`

- NVIDIA | overseas | ⭐ | https://nvidianews.nvidia.com/cats/driving.xml
- Aurora Innovation | overseas | | https://aurora.tech/rss.xml
- Not A Tesla App | overseas | ⭐ | https://www.notateslaapp.com/rss
- The Driverless Digest | overseas | ⭐ | https://thedriverlessdigest.com/feed

---

## 行业媒体 RSS（大盘源，需关键词过滤）

> **与上面「直接订阅 RSS」的区别**：上面是公司新闻室，条条相关，不过滤；
> 这里是综合财经/科技媒体，**绝大多数内容与自动驾驶无关**，脚本会用
> `MEDIA_TOPIC_KEYWORDS`（见 `scripts/python_rss_fetch.py`）做主题过滤，
> 只有命中自动驾驶关键词的条目才进入管线。
>
> **作用**：这些源返回的是**发布方真实永久链接**，不经过 Google News 包装，
> 因此不存在链接过期/搜不到的问题。凡是能被这些源覆盖到的新闻，链接质量最高。
>
> 国内源经自部署 RSSHub 转换。注意 RSSHub **没有**汽车垂直媒体路由
> （汽车之家 / 第一电动 / 盖世汽车 / 懂车帝 / 车东西均不存在），
> 这部分仍只能靠 Google News 搜索召回。
>
> 格式：`媒体名 | 地区 | 是否重点 | RSS URL`
> 最后验证：2026-09-01（括号内为当次抓取条目数）

### 国外

- Electrek | overseas | ⭐ | https://electrek.co/feed/
- CnEVPost | overseas | ⭐ | https://cnevpost.com/feed/
- The Verge Transportation | overseas | | https://www.theverge.com/rss/transportation/index.xml
- Tech Times | overseas | | https://www.techtimes.com/rss/archives/archives.xml
<!-- Denver Gazette 于 2026-09-03 被 Phase 5 健康告警发现返回 0 条：其 RSS 全部路径
     （/feed/、/news/feed/、search?f=rss、gazette.com）均 403，站点已整体封禁我们。
     已改挂到 data/local_media.json 的 Waymo/Denver 下——Track B 走 Google News
     的 site: 查询，不直接访问对方服务器，可绕开封禁，实测仍能命中。 -->

### 个人博主（X via 自部署 RSSHub + 个人博客）

> **为什么放在过滤区而不是上面的「X（Twitter）RSS 订阅」**：那一区是公司官方账号，条条相关、不过滤；
> 个人博主会混发生日祝福、SpaceX、车主俱乐部活动等无关内容，必须过主题关键词。
> 实测（2026-09-03）：@XanderSky 15 条留 8、@SawyerMerritt 13 条留 8，
> 车队数量、Cybercab 目击、Robotaxi 实测这类硬信号全部保留，噪音正确丢弃。
>
> **价值**：这两位常常比媒体更早发出一手信息。例如 @SawyerMerritt 的
> 「Tesla 刚给 Robotaxi 车队新增 106 辆 Model Y」——**车队数量变化是媒体很少报道但对判断扩张节奏最直接的指标**。
>
> **2026-11-02 新增 Freda Duan（用户指定）**：投资分析师，X 账号 @FredaDuan 与其 Substack 博客 Robonomics（robonomics.substack.com，作者署名 FD，
> 即 substack.com/@robonomics）。内容横跨 Robotaxi、AI 基础设施、AI 制药、短剧等，必须过主题关键词；Robonomics 原在「直接订阅 RSS」不过滤区，
> 因非自动驾驶文章占多数，移到这里。价值在于 Tesla / Waymo 的运营数据测算与行业判断（如 3Q26「Fact Check on Self Driving」）。
>
> **2026-12-10 新增两个账号，补 Reddit 关停后的社区一手信息**（Reddit RSS 已于 2026-11 中旬整体关闭，见下方「社区 / 媒体 RSS」说明）：
> - **@robotaxitracker**（Robotaxi Tracker，日报里多次引用其服务区面积测算）：Waymo / Tesla / Zoox 服务区扩张面积、德州 DMV 登记变化，近 30 天 95% 帖子命中主题关键词
> - **@niccruzpatane**：Tesla / Cybercab 目击、上线与车队动态，近 30 天 79% 命中
> - 测过但没加：@JoeTegtmeyer（21%，多为 Giga Texas 工厂航拍）、@AIDRIVR（37%，多为 FSD L2 实测）、@TeslaNewswire（75%，与 @SawyerMerritt 高度重复）、@SafeStreetRebel（近期全是自行车道与公交话题）、@teslaownersSV（14%）。
>   Reddit 上最常被选进周报的「Waymo 乘客 / 路人拍到的异常行驶」暂时没找到对应的 X 账号，这类事件有媒体跟进时由 Track B 本地媒体补上

- X/@XanderSky | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/XanderSky
- X/@SawyerMerritt | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/SawyerMerritt
- X/@FredaDuan | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/FredaDuan
- X/@robotaxitracker | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/robotaxitracker
- X/@niccruzpatane | overseas | | http://127.0.0.1:1200/twitter/user/niccruzpatane
- Robonomics | overseas | ⭐ | https://robonomics.substack.com/feed

### 公司官方 X（内容混杂，需关键词过滤）

> **为什么过滤**（2026-12-01 实测近 60 天帖子，括号内为能通过 `MEDIA_TOPIC_KEYWORDS` 的比例）：
> 这些公司的官方账号以车型、财报、营销、非自动驾驶业务为主——Tesla 45%、Uber 23%、Lyft 20%、Lucid 27%、Rivian 0%、NVIDIA 5%、
> Aptiv 15%、蔚来 0%、小鹏 5%、Avride 20%、元戎启行 28%、Tensor 22%、inDrive 13%、Bolt 5%。放在不过滤区会每天灌入大量无关内容。
> 代价：不含关键词的自动驾驶帖（如只写城市名的开城预告）可能被滤掉，这类消息通常也会被 Google News / Track B 召回。
> 新增账号（用户 2026-12-01 要求补充 X 渠道）：@LucidMotors、@AvrideAI、@DeepRoute_ai、@TensorAuto、@inDrive（小马智行哈萨克斯坦合作方）、
> @boltapp（Bolt 自动驾驶进展，Phase 4b 也会单独查）、@Baidu_Inc（替代失效的 @BaiduApollo）。
> 未加入：@KodiakRobotics（货运卡车）、@Hyundai_Global / @Stellantis（近 60 天自动驾驶相关 0 条）、Momenta（@momenta_ai 2022 年后停更）、
> 地平线 / Woven by Toyota / 42dot / Tesla_AI（RSSHub 无法访问或账号不存在）、@MOIA（该 handle 不是 MOIA 官方）。

- Tesla | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/Tesla
- Uber | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/uber
- Lyft | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/lyft
- Lucid | overseas | | http://127.0.0.1:1200/twitter/user/LucidMotors
- Rivian | overseas | | http://127.0.0.1:1200/twitter/user/Rivian
- NVIDIA | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/nvidia
- Aptiv | overseas | | http://127.0.0.1:1200/twitter/user/Aptiv
- Avride | overseas | | http://127.0.0.1:1200/twitter/user/AvrideAI
- Tensor | overseas | | http://127.0.0.1:1200/twitter/user/TensorAuto
- inDrive | overseas | | http://127.0.0.1:1200/twitter/user/inDrive
- Bolt | overseas | | http://127.0.0.1:1200/twitter/user/boltapp
- 萝卜快跑 (Apollo Go / 百度) | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/Baidu_Inc
- 蔚来 (NIO) | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/NIOGlobal
- 小鹏 (XPeng) | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/XPENG_Global
- 元戎启行 (DeepRoute) | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/DeepRoute_ai

### 国内（via 自部署 RSSHub）

- 36氪 快讯 | china | ⭐ | http://127.0.0.1:1200/36kr/newsflashes
- 雷峰网 AI | china | ⭐ | http://127.0.0.1:1200/leiphone/category/ai
- 财新 最新 | china | ⭐ | http://127.0.0.1:1200/caixin/latest
- 第一财经 头条 | china | | http://127.0.0.1:1200/yicai/headline
- 钛媒体 最新 | china | | http://127.0.0.1:1200/tmtpost/new
- 华尔街见闻 | china | | http://127.0.0.1:1200/wallstreetcn/news/global?limit=50
- 虎嗅 24小时 | china | | http://127.0.0.1:1200/huxiu/moment
- 界面 VIP | china | | http://127.0.0.1:1200/jiemian/pro/lists/12
- IT之家 | china | | http://127.0.0.1:1200/ithome/it

---

## X（Twitter）RSS 订阅（via 自部署 RSSHub）

> RSSHub 实例：**本机 Docker 容器 `rsshub`，地址 http://127.0.0.1:1200**（2026-10-19 起替代 Railway，省去每月 $5）。国内媒体源与全部 X 源均已切到本地（X 源 24 个账号于 2026-10-19 逐个与 Railway 对比验证）。
> 认证变量：`TWITTER_AUTH_TOKEN`，存在 `/root/.config/rsshub/rsshub.env`（600 权限，不进 git）
> Cookie 约每 1-2 个月失效，失效后在本机终端运行 `scripts/set_twitter_token.sh` 粘贴新值即可（会重建容器并验证）。
> ⚠️ token 缺失或失效时本地 RSSHub **仍返回 200**：约一半账号给出一年前的旧推文，另一些返回 503。健康检查用「最新推文是否超过 30 天」识别（`TWITTER_STALE`）。
> 格式：`公司名 | 地区 | 是否重点 | RSS URL`
>
> **本区只放纯自动驾驶公司的账号，不过滤**（2026-12-01 调整）。车企、出行平台、芯片厂等内容混杂的公司账号已移到
> 「行业媒体 RSS → 公司官方 X（内容混杂，需关键词过滤）」。Tesla Robotaxi 由已停更的 @teslarobotaxi（最后一条 2025-07）换为官方 @robotaxi；
> 删除 @grabsg（最后一条 2025-08，Grab 无活跃替代账号）与 @BaiduApollo（RSSHub 路由持续 503，误报 `TWITTER_AUTH_EXPIRED`，改用 @Baidu_Inc 进过滤区）。

- Waymo | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/waymo
- Tesla Robotaxi | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/robotaxi
- Zoox | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/zoox
- Wayve | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/wayve_ai
- Aurora Innovation | overseas | | http://127.0.0.1:1200/twitter/user/aurora_inno
- Nuro | overseas | | http://127.0.0.1:1200/twitter/user/nuro
- Mobileye | overseas | | http://127.0.0.1:1200/twitter/user/Mobileye
- Motional | overseas | | http://127.0.0.1:1200/twitter/user/MotionalDrive
- May Mobility | overseas | | http://127.0.0.1:1200/twitter/user/May_Mobility
- Waabi | overseas | | http://127.0.0.1:1200/twitter/user/waabi_ai
- 小马智行 (Pony.ai) | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/ponyai_tech
- 文远知行 (WeRide) | overseas | ⭐ | http://127.0.0.1:1200/twitter/user/WeRide_ai

---

## X（Twitter）官方账号

> RSSHub 公共实例（rsshub.app）已封锁 Twitter 路由（2025 年起），需自部署 RSSHub 并配置 Twitter Cookie 才能使用。
> 账号已验证，待自部署接入后直接启用。
> 自部署参考：https://docs.rsshub.app/deploy/  免费平台：Vercel / Railway / Render

| 公司 | X 账号 | 地区 | 重点 |
|------|--------|------|------|
| Waymo | @waymo | overseas | ⭐ |
| Tesla | @Tesla | overseas | ⭐ |
| Tesla Robotaxi | @teslarobotaxi | overseas | ⭐ |
| Zoox | @zoox | overseas | ⭐ |
| Wayve | @wayve_ai | overseas | ⭐ |
| Uber | @uber | overseas | ⭐ |
| Lyft | @lyft | overseas | ⭐ |
| Grab | @grabsg | overseas | ⭐ |
| Aurora Innovation | @aurora_inno | overseas | |
| Nuro | @nuro | overseas | |
| Mobileye | @Mobileye | overseas | |
| NVIDIA | @nvidia | overseas | ⭐ |
| Rivian | @Rivian | overseas | |
| Motional | @MotionalDrive | overseas | |
| May Mobility | @May_Mobility | overseas | |
| Waabi | @waabi_ai | overseas | |
| Aptiv | @Aptiv | overseas | |
| Pony.ai（小马智行） | @ponyai_tech | china | ⭐ |
| WeRide（文远知行） | @WeRide_ai | china | ⭐ |
| Baidu / Apollo | @BaiduApollo | china | ⭐ |
| NIO（蔚来） | @NIOGlobal | china | ⭐ |
| XPeng（小鹏） | @XPENG_Global | china | ⭐ |

---

## 社区 / 媒体 RSS（Reddit 热帖）——已停用

> **2026-12-10 停用。** Reddit 于 2026-09-30 宣布关闭 RSS，约 11 月 17 日起所有版块、用户、多版块合集的 RSS（含登录用户的私人 RSS 链接）一律返回 "Not Found"，
> 官方明确不提供替代；公开 Data API 新申请需审批、预计 2027 年 3 月关闭。日报从 11-20 前后起连续无 Reddit 条目即此原因——**不是 IP 被封**，
> 换住宅 IP（2026-12-10 实测 IPRoyal 静态住宅 IP）和登录读取都无效。过去被选进周报的 Reddit 内容主要是乘客 / 路人一手视频，
> 替代见上方「个人博主」区 2026-12-10 新增账号。原订阅（勿恢复）：r/SelfDrivingCars、r/Waymo、r/teslamotors 的 `/new/.rss`。

---

## 元数据
- 总计：约 89 家公司
- ⭐ 重点公司：23 家（每语种最多抓取 10 条）
- 普通公司：约 66 家（每语种最多抓取 5 条）
- 直接订阅 feed：公司新闻室 + 纯自动驾驶公司 X（不过滤）+ 行业媒体 / 个人博主 / 混杂公司 X（过主题关键词）；Reddit 已于 2026-12-10 停用
- 最后更新：2026-09-01（新增「行业媒体 RSS」大盘源，全部已验证可出条目）
