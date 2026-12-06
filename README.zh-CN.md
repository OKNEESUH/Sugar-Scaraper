# Sugar Scraper

<p align="center"><em>一个账号的全部 Reels 和帖子，存到你自己的硬盘上，分辨率取 Instagram 实际提供的最大档。</em></p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows-0078D4">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-2ea44f">
  <img alt="Changelog" src="https://img.shields.io/badge/changelog-0.2.14-555">
</p>

Sugar Scraper 是一个 Windows 桌面小程序，用来给**一个公开的 Instagram 账号**留档：先把链接收下来，记住哪些已经下过，然后只下你勾选的视频和图片。没有浏览器插件，不经过任何第三方服务器。

整个流程就四步：

1. **收** —— 用真实浏览器打开主页网格，把 `/reel/` 和 `/p/` 链接按时间倒序记下来。
2. **看** —— 列表带封面、日期和搜索框，先看清楚有什么，再决定下什么。
3. **下** —— 一个按钮处理当前标签页，右键可以指定格式；文件按账号分文件夹。
4. **记** —— 归档不断增长，下载历史避免重复保存，“Recent”记住你用过的账号。

| | |
| --- | --- |
| **收** | 只收 Reels，或连图片帖一起（`--posts`）。自己滚动网格、跳过置顶重复、遇到已有的链接就停。 |
| **看** | 两个标签页（Videos / Posts），封面后台解码，搜索、按发布时间或收录顺序排序、勾选框、`Space` / `Return` 快捷键。 |
| **下** | 视频（mp4）、音频（mp3）、图片（含每张轮播），或视频+图片一次下完；取 Instagram 提供的最大档。 |
| **记** | 下载历史（✓ 标记 + 重复下载确认）、Recent 账号、发布日历、可拉取的共享 feed。 |
| **不挡路** | 下载在后台线程跑，带进度条，窗口照常可用；除了 `~/.sugar-scraper` 和你选的下载目录，不往别处写东西。 |

---

## 安装

### Windows 安装包（推荐）

从 [最新 Release](https://github.com/OKNEESUH/Sugar-scraper/releases/latest) 下载 **`sugarScraper-Setup.exe`**，**放在本地文件夹**（下载/桌面）里双击，不要在 OneDrive 同步目录里直接运行。

- 按用户安装，不需要管理员权限，位置 `%LOCALAPPDATA%\Programs\sugarScraper`。
- 自带 Python 3.12 和 ffmpeg，干净机器也能直接装。
- 开始菜单里会出现 **Sugar Scraper**。

### 便携包

下载 `sugar-scraper-<版本>.zip`，解压后：

```bash
python -m pip install -r requirements.txt
python -m playwright install firefox
python -m sugarscraper.gui
```

### 从源码

```bash
git clone https://github.com/OKNEESUH/Sugar-scraper
cd Sugar-scraper
python -m pip install -e .
python -m playwright install firefox
sugar-gui        # 或 sugar --help
```

需要 Python 3.10 以上。Linux / macOS 上 Playwright 还要装系统依赖（`playwright install-deps`）。

---

## 五步上手

```text
1. 打开软件 → Log in（会弹 Firefox 打开 instagram.com，在那边登录后回来）。
2. 填账号名（或从 RECENT 里点一个）→ Sync。
3. 等网格收完，封面陆续出现，顶部显示共有多少条链接。
4. 切到 Videos 或 Posts 标签，勾选要的，按粉色按钮。
5. 文件在 下载 → <账号> → video / audio / images。
```

---

## 界面速览

![主界面（浅色）](docs/window-light.png)

- **顶栏**：品牌、搜索、*Update*（只有点了才联网）、*History*、*Refresh*、明暗主题。
- **ACCOUNT**：账号输入、*Load*、*Log in*、*Sync*（真正访问 Instagram 的是它）。
- **RECENT**：最近三个账号做成 chip；*Manage recent…* 打开完整列表。
- **CAPTURE / SELECT**：*Also collect posts*、*Fetch all covers*、*Select videos*、*Select images*、*Clear selection*。
- **TOOLS**：*Calendar*（发布日历）、*Downloads*（打开文件夹）。
- **列表**：两个标签页，一行一条，封面 + 日期 + 链接 + 复制单元格；`✓` 表示已经在历史里。
- **预览卡**：封面、日期、链接、主下载按钮，以及 *Fetch cover / Copy link / Open*。
- **ACTIVITY**：日志 + 进度条，例如 `Downloading 7 / 12 · DgdAa94Rnv5 · 64%`。

深色主题只是换配色，不改布局：

![主界面（深色）](docs/window-dark.png)

---

## 下载

### 标签页决定格式

不再有全局格式开关：在 **Videos** 里选中的行下视频，在 **Posts** 里选中的行下图片，混选就是 **Download video + images**。按钮文字会写清楚“下什么、下几条”。

音频仍然可以右键 *Download audio*，或命令行 `--audio`。

### 画质

- **视频**：向 yt-dlp 要 `bestvideo+bestaudio`，即最大的**分离**视频流 + 最好音频，用自带 ffmpeg 合成。Reels 实测是 **1080×1920**（预合并档最高只有 720p）。例：26 秒的 reel → 5,625,848 B / 1080×1920 / 1647 kb/s。
- **图片**：从帖子页自带 JSON 里取**最宽**候选，轮播每张都按原图存（实测 3024×4032，单张约 1.9–2.1 MB）。
- **兜底**：私有接口返回空体时，用真实浏览器打开帖子，从渲染后的页面 JSON 里取媒体。Cookie 只发给 `instagram.com`、`cdninstagram.com`、`fbcdn.net`。

### Reels、帖子、轮播

- Reels：`/reel/<code>/`，`product_type = "clips"`，一条视频。
- 图片帖：`/p/<code>/`，单图或轮播（2–20 张，`carousel_media[]`）。
- 混合轮播也存在；`--images` 只拿图片，`--video` 只拿那段视频。
- 第一次勾选 *Also collect posts* 的扫描会把整个网格走一遍（这样夹在已知 reels 后面的旧图片帖也能收到）；之后 Sync 遇到已有链接就会提前停止。

### 下载历史

![下载历史](docs/history.png)

每次保存都会写进 `~/.sugar-scraper/data/history.json`（shortcode、类型、模式、文件、时间）。列表里这些行前面有 `✓`；**全选/Select videos/Select images 仍然会选中它们**，但按下下载时会先问：

> 3 of the 12 selected items are already in your download history. Download them again?

*取消*就什么都不做，*继续*就重下。**History** 窗口能看到每条记录和封面，并支持 *Download again / Open file / Open folder / Forget*。

### Recent 账号

![Recent 账号](docs/recent.png)

载入过的账号记在 `~/.sugar-scraper/data/searches.json`（最多 30 个，最新在前）。侧栏显示最近三个 chip，**Manage recent…** 里可以 *Use* / *✕* / *Clear all*。完全不读你的下载文件夹。

---

## 发布日历

![发布日历](docs/calendar.png)

点 *Calendar* 打开月历，颜色深浅代表当天收录了多少条。悬浮看数量，点某天可以复制当天链接（或把列表过滤到那天）。没有数据的年份不会出现。

---

## 命令行

窗口能做的都有对应子命令，适合定时任务和脚本化清理：

```text
sugar login                  登录一次，保存 cookie
sugar scrape [-u NAME]       收集链接（加 --posts 连图片帖一起收）
sugar sync [-u NAME]         收集，并顺手抓最新的
sugar run [-u NAME] [-n N]   收集 → 抓取 → 下载一条龙
sugar list [-u NAME]         打印归档表格
sugar download <链接>…       下载指定链接
sugar history [-u NAME]      查看 / --forget / --clear 下载历史
```

常用参数：

| 参数 | 含义 |
| --- | --- |
| `--posts` | 连图片帖和轮播一起收，不只 Reels |
| `--video` / `--images` / `--both` | 限定或组合格式（download 命令里互斥） |
| `--audio` | 只下音轨（mp3） |
| `--force` | 已在历史里的也重新下 |
| `-o/--output DIR` | 本次输出目录 |
| `-n/--count N` | `run` 这次抓几条新链接 |

例子：

```bash
sugar sync -u angelina.zhq                     # 收新 Reels
sugar sync -u angelina.zhq --posts             # 连图片帖一起收
sugar download https://www.instagram.com/reel/DgdAa94Rnv5/ --video
sugar download https://www.instagram.com/p/DfNS14Eksao/ --images -o D:\media
sugar download all --both                      # 所有 reel + 所有帖子图片
```

---

## 文件都在哪

| 路径 | 内容 |
| --- | --- |
| `%LOCALAPPDATA%\Programs\sugarScraper` | 安装后的程序（安装包版） |
| `~/.sugar-scraper/cookies.txt` | Playwright 导入的 Firefox 会话（按密码对待） |
| `~/.sugar-scraper/data/<账号>/links.json` | 该账号的归档（同目录还有 `links.csv` / `links.txt`） |
| `~/.sugar-scraper/data/history.json` | 下载历史 |
| `~/.sugar-scraper/data/searches.json` | 记住的账号 |
| `~/.sugar-scraper/thumbnails/` | 封面，压缩成 48×72（列表）和 260×400（预览） |
| `./downloads/<账号>/video` `audio` `images` | 下载的文件，按格式分目录 |

设置 `SUGARSCRAPER_HOME` / `SUGARSCRAPER_DOWNLOADS` 可以挪动数据目录和输出目录。

---

## 性能记录

在 556 条归档上实测：

| 操作 | 之前 | 现在 |
| --- | --- | --- |
| 渲染 556 行带真封面 | 阻塞 962–1,069 ms | **59 ms 返回**，封面后台继续贴 |
| 搜索框连打 5 个字符 | 重建 5 次 | **重建 1 次**（120 ms 合并） |
| 明暗主题切换 | 整棵树重建 381 ms | **原地换色 55 ms** |
| 批量下载第二条 | 每次都新开浏览器 | **共享浏览器（每帖省约 2.4 s）** |
| 3 张轮播 | 串行 | **5 路并发** |

---

## 出问题怎么办

| 现象 | 处理 |
| --- | --- |
| Sync 之后还是 *No links yet* | 先登录；网格需要登录态。点 `Log in` 会打开 Firefox。 |
| CLI 提示 `Skipping … already in history` | 正常行为。要重下加 `--force`，或在界面弹窗里选继续。 |
| `There is no video in this post` | 这是图片帖。用 `--images`，或让 Posts 标签自动路由。 |
| 突然间全部失败 | Instagram 对这个 IP 限流了。等几分钟、保持 cookie 新鲜（`Log in`）、再试。 |
| 安装包一闪就退出 | 换到本地文件夹再运行，别在 OneDrive 目录里。 |
| 点 Update 后提示 *Keeping v0.2.14* | 你选择了不更新。这个按钮只在按下时才检查。 |

---

## 目录结构

```text
sugarscraper/
  gui.py         Tkinter 窗口、列表、预览、下载、主题
  collect.py     用 Playwright 收集 reel/post 链接
  download.py    yt-dlp + 页面 JSON 兜底，处理视频/音频/图片
  history.py     下载记录
  searches.py    记住的账号
  store.py       每账号归档（json/csv/txt）
  thumbs.py      封面下载与压缩
  browser.py     Playwright profile、cookie 导入导出
  cli.py         子命令
  updater.py     GitHub release 检查（按需）
installer/       Inno Setup 脚本、图标、setup-env.ps1
tests/           离线单元测试
docs/            README 用到的截图
```

---

## 署名与许可

基于 **[lem0nbleach/sugar-scraper](https://github.com/lem0nbleach/sugar-scraper)** 构建 —— 同样的思路和骨架（Playwright 收集、按账号归档、封面预览）。本仓库重做了界面，增加了图片帖收集、三种下载模式、下载历史、Recent 账号、发布日历，以及原地切换主题。与原项目无隶属关系，也未获其背书。

原项目 © lem0nbleach。本仓库新增部分以 MIT 许可发布（见 [LICENSE](LICENSE)）；上游项目本身未附带许可证，其代码仍保留所有权利。

Instagram 是 Meta 的商标。请仅用于归档你本来就能看到的内容，并遵守 Instagram 的服务条款与发布者的权利。
