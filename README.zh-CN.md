# Sugar Scraper（中文说明）

[English](README.md) · 中文

> **本项目基于 [@lem0nbleach](https://github.com/lem0nbleach) 的
> [`sugar-scraper`](https://github.com/lem0nbleach/sugar-scraper) 继续开发。**
> 原始思路、采集器、Firefox 会话导入、归档格式与这份文档的骨架都出自原作者；本仓库只做增量改造，
> 与原作者无隶属关系。

一台只在本机运行的小工具：把一个 Instagram 账号的媒体走一遍、记下来，并放到你能找到的地方。

对某一个账号：

1. **收集** 全部 Reels 链接；加上 `--posts` 时，连同普通帖子（`/p/`）一起收。按发布时间倒序，按 shortcode 去重。
2. **预览** 压缩后的封面：列表里 48×72，右侧 260×400。
3. **下载** 你勾选的内容 —— `.mp4` 视频、`.mp3` 音频，或一条帖子里的全部图片（含每张轮播图），
   分别落到 `downloads/<账号>/video|audio|images`。

| 浅色主题 | 深色主题 |
| --- | --- |
| ![主界面（浅色）](docs/window-light.png) | ![主界面（深色）](docs/window-dark.png) |

![发布日历](docs/calendar.png)

---

## 先读这一段

- Instagram 的用户协议禁止自动化抓取，公开账号也不例外。只对你自己的、或已获明确授权的账号运行；
  不要把别人的媒体二次发布。
- `~/.sugar-scraper/` 里是真实的浏览器配置和 cookie，请按密码对待：不要提交、不要打包进发布物。
- 本工具从不索要你的 Instagram 密码，只读取你 Firefox 里已有的 `instagram.com` cookie。

## 和上游的区别

| | 上游 | 本仓库 |
| --- | --- | --- |
| 采集范围 | 只有 `/reel/` | Reels，以及 `--posts` 的 `/p/` 帖子与轮播 |
| 下载格式 | 视频、音频 | 视频、音频、**图片**（每张轮播）、**`--both`** |
| 列表 | 单表 | **Videos / Posts 两个标签页**，共用同一份归档 |
| 主题 | 仅深色 | **浅色 / 深色**，记在 `~/.sugar-scraper/ui.json`，右上角原地切换约 55 ms |
| 外观 | 直角 | 圆角胶囊、更安静的配色（主色 `#FB7299`） |
| 安装包 | — | 机器上已有 Python 3.12 时直接复用，python.org 不可达时回落镜像 |

其余部分 —— 采集器、shortcode 时间戳解码、Firefox cookie 导入、归档结构、共享 feed、自动更新 ——
都出自原作者。详见 [English README 的 Credits](README.md#credits) 与 [NOTICE](NOTICE)。

## 环境要求

- **Python 3.10+**（Windows 安装包自带 3.12；Linux/Nix 由 flake 提供）
- **Firefox** 且已登录 Instagram（用于导入会话），或者用界面里的 **Login** 按钮登录一次
- 首次运行需要联网（安装包下载 Python 与依赖；封面在你自己机器上抓取）

## 安装

### Windows 安装包（推荐）

1. 从 Releases 下载 `sugarScraper-Setup.exe`，或自己构建：`installer\build-installer.bat`
2. **从本地文件夹运行**（下载、桌面）。直接放在 OneDrive 同步目录里运行会报
   `Setup was unable to create the directory ...\Temp\is-XXXX.tmp. Error 5: 拒绝访问` —— 那是同步客户端拦截，不是安装脚本的问题。

安装是当前用户级（不提权），会建开始菜单/桌面快捷方式、下载 Python 3.12 与依赖，并注册卸载程序。
安装包没有代码签名，SmartScreen 可能提示：**更多信息 → 仍要运行**。

卸载会保留 `downloads\` 与 `%USERPROFILE%\.sugar-scraper`。重复运行安装包等于升级，不会装出第二份。

### 便携 zip（Windows）

1. 安装 **Python 3.10+**（安装时勾选 *Add python.exe to PATH*）
2. 解压项目
3. 双击 **`install.bat`** 一次（创建 `.venv`、装依赖、下载 Playwright 的 Firefox）
4. 在 Firefox 里登录 Instagram（密码管理器照常可用），或用界面的 **Login**
5. 双击 **`sugar-gui.bat`**

### Linux / Nix

```bash
direnv allow     # 或 nix develop
sugar-gui        # 同一个界面
sugar sync       # 命令行
```

### 从源码安装

```bash
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e .
playwright install firefox
sugar-gui
```

## 第一次使用

1. **ACCOUNT** —— 默认已填一个账号；换成别的、或直接粘贴主页链接，回车或点 **Load**。每个账号的归档互不干扰。
2. **Sync** —— 从最新往下走，遇到库里已有的链接就停，所以只新增。勾上 **Also collect posts** 会把普通帖子
   一起收；此时扫描不再因“遇到已知 Reels”而提前停下，而是扫完再过滤掉已知条目。
3. **两个标签页** —— `Videos · N` 与 `Posts · M` 是同一份归档的两个视图；勾选、搜索、排序、预览都跟随当前标签页。
4. **Download only** —— 一组单选决定格式，主按钮跟着变：

   | 单选 | 按钮 | 行为 |
   | --- | --- | --- |
   | **Video** | `Download video (N)` | Reels 存 `.mp4`；图片帖仍存图片（它没有视频轨） |
   | **Images** | `Download images (N)` | 全部选中项的每张图（含轮播），存 `images/` |
   | **Both** | `Download video + images (N)` | Reels 存视频、帖子存图片，一趟下完 |
   | **Audio** | `Download audio (N)` | 只存 `.mp3` |

   文件落在 `downloads/<账号>/video`、`/audio`、`/images`。
5. **Select videos / Select images** 只勾选对应类型的行（并跳到对应标签页）；**Clear selection** 清空。
6. **Calendar** 打开按月的发布日历：悬停看当天数量，点一天就把列表过滤到那天。
7. **Fetch all covers** 为随包归档补齐封面（可断点续抓，已有的跳过）。
8. **Dark theme / Light theme** 切换配色，记在 `~/.sugar-scraper/ui.json`。

键盘与鼠标：**空格**切换勾选、**Ctrl+C** 复制选中链接、**双击**打开原帖、右键菜单可复制/下载视频/下载音频/下载图片/打开。

## 命令行

`sugar` 只是 `python -m sugarscraper` 的包装，两种写法等价。

| 命令 | 作用 |
| --- | --- |
| `sugar login [--browser firefox\|chromium] [--force]` | 导入 Firefox 会话，或在自动化浏览器里登录 |
| `sugar scrape` | 收全部 Reels 链接（加 `--posts` 收帖子），按时间倒序 |
| `sugar sync [-n N] [--posts]` | 登录后只收新链接，遇到已存链接即停 |
| `sugar run [-n N] [--posts] [-o DIR]` | 同 `sync`，并把新增的立刻下载 |
| `sugar list [-u HANDLE] [-n N]` | 打印已存链接 |
| `sugar download [SELECTION]` | 下载已存条目 |

`scrape` / `sync` / `run` 共有参数：`-u/--username`、`--browser`、`--headless`、`--max-scrolls`（默认 600）、
`--posts`、`--debug`。

```bash
sugar run                       # 登录 -> 收新链接 -> 下载
sugar sync -n 5                 # 只要 5 条
sugar sync --posts              # 连普通帖子一起收

# 四种下载模式互斥，各自落自己的文件夹
sugar download 1 --video        # 只下 mp4      -> video/
sugar download 1 --images       # 只下图片      -> images/
sugar download 1 --audio        # 只下 mp3      -> audio/
sugar download all --both       # Reels 下视频 + 帖子下图片，一趟完成

# 选择方式：1、1-5、all，或直接给帖子 URL
sugar download https://www.instagram.com/angelina.zhq/reel/DgdAa94Rnv5/
```

不带格式参数时：Reel 存视频，`/p/` 帖子存图片。同时给两个格式会被拒绝：
`Choose only one of --video, --images.`

## 排序是怎么来的

采集器在已登录的浏览器里打开主页，滚动到网格不再增长，沿途记录每个链接的 shortcode
（始终收 `/reel/`，加 `--posts` 时也收 `/p/`）。同时解析 Instagram 自己的 XHR/fetch 响应，
为每个 shortcode 取上传时间，最后按时间倒序。

按时间而不是按屏幕位置排序，是因为**置顶帖**会一直停在网格顶部，与发布时间无关。
缺少时间戳时，该链接退回“网格顺序”，排在有时刻的条目之后。

Instagram 并不总给 `taken_at`。缺失时用 shortcode 反推：shortcode 是 base64 编码的媒体 ID，
高位就是上传时间。这类日期在表格里标 `~`，在 `links.json` 里带 `"estimated": true`；
反推值随上传顺序单调递增，所以“最新在前”仍然成立。

每次保存按 shortcode 去重。`sync` 把它当作停止条件：网格是最新在前，遇到已存条目就说明更老的都存过了。
勾上 **Also collect posts** 后该停止条件被关闭（帖子和 Reels 混在一条时间线里），改为扫完之后再过滤掉已知 Reels。

## 图片是怎么下的

Instagram 用 `product_type: "clips"` 标记 Reels，其余（`feed`、`carousel_container`）就是普通帖子。
默认只收 Reels；`--posts` / **Also collect posts** 才会去看 `/p/`。

图片下载不走 yt-dlp 的视频路径（图片帖没有视频轨，yt-dlp 会正确报 `There is no video in this post`），而是：

1. 轮播帖若有 yt-dlp 能解析的每张图元数据，就用它；
2. 否则直接读帖子页面：每个 `image_versions2` 候选里取最宽的一张，兜底 `display_url`，再兜底 `og:image`。

文件名为 `<shortcode>.jpg`（单图）或 `<shortcode>_01.jpg`、`_02`……（轮播），按内容哈希去重，单文件上限 24 MB。

## 封面与缓存

封面不进仓库。每张封面先走 Instagram 的 oEmbed 拿 640 px 缩略图；失败则用同步时记下的 URL；
更老的链接再兜底 yt-dlp 的仅缩略图模式。全部用 Pillow 重新编码为 48×72 的列表缩略图与 260×400 的预览，
JPEG 质量 72 与 64 —— 单张约 8–15 KB，556 条的归档约 5–8 MB。缓存在 `~/.sugar-scraper/thumbnails/`，
抓取失败的会进 6 小时退避。

## 共享 feed（可选）

朋友之间可以自动共享同一份归档。默认只对 `angelina.zhq` 开启，其它账号仅本地。该账号每次同步会先拉取共享列表、
按 shortcode 合并，再把本地归档推回去。GitHub 负责存储，但匿名写会被拒，所以用一个很小的 Cloudflare Worker
持有 token —— 见 [`worker/README.md`](worker/README.md)。

- 用 `SUGARSCRAPER_FEED_URL` 或 `~/.sugar-scraper/remote.json` 改地址
- `SUGARSCRAPER_NO_REMOTE=1` 关闭共享
- 拉取与推送都是“尽力而为”：Worker 挂了，同步照常工作

## 下载历史

Sugar Scraper 会记住哪些内容已经下载过。记录写在 `~/.sugar-scraper/data/history.json`，下载完成时写入；
来源是软件自己存的链接，不会去扫下载文件夹。

- 已下载过的行，日期前会有 `✓`，并且整行变灰。
- **Select videos** / **Select images** 仍然全选；点下载时会弹窗告诉你“其中 N 条以前下载过”，
  选**继续下载**就重新下，选**取消**就什么都不动。
- **History**（顶栏）打开历史列表，**每一行都带封面缩略图**：可以重新下载、打开文件或所在文件夹、从历史里删掉一条。
- 下载在后台跑：窗口照常可用，**Open downloads** 随时能开；ACTIVITY 里有进度条，
  显示当前第几条、百分比（`Downloading 3 / 12 · DgdAa94Rnv5 · 64%`）。
- 命令行同样会问（`Download them again? [y/N]`），`--force` 跳过提问；`sugar history` 列出历史，
  `--forget` / `--clear` 删除。

![下载历史窗口](docs/history.png)

## 下载失败的回退

Instagram 有时会给 yt-dlp 一份空响应（`Failed to parse JSON`）。这时程序会用真实浏览器
（Playwright + 你已登录的 profile）打开这条帖子，再从页面自己的 JSON
（`PolarisPostRootQuery`）里取出视频地址和每张轮播图 —— 私有 API 被限流时这条路依然可用。
两条路都失败时，日志里会同时给出两边的原因。

## 更新

装好的 Windows 版不会自己去查新版本：只有你点了 **Check for updates** 才会请求 GitHub。有新版本时会问“是否下载并安装”，
选**不安装**就保持当前版本，按钮也变回 *Check for updates*，想更时再点。
同意后会静默运行安装包并重启。
从 v0.1.13 起，更新助手会等应用退出并校验新版本。`%USERPROFILE%\.sugar-scraper\` 与 `downloads\` 永远不动。

便携版不自动更新：换掉文件夹，再跑一次 `install.bat`。

## 文件都在哪

| 路径 | 内容 |
| --- | --- |
| `~/.sugar-scraper/profiles/firefox/` | Playwright 的 Firefox 配置 |
| `~/.sugar-scraper/cookies.txt` | 从 Firefox 导入的 Netscape cookie（yt-dlp 用） |
| `~/.sugar-scraper/thumbnails/` | 压缩后的封面 |
| `~/.sugar-scraper/data/<账号>/links.json` | 该账号的倒序归档（含时间戳） |
| `~/.sugar-scraper/data/<账号>/links.txt` / `.csv` | 纯 URL 列表 / 表格导出 |
| `~/.sugar-scraper/data/state.json` | 上次使用的账号 |
| `~/.sugar-scraper/ui.json` | `{"theme": "light"}` 或 `{"theme": "dark"}` |
| `~/.sugar-scraper/remote.json` | 可选：共享 feed 地址与密钥 |
| `sugarscraper/seed/links.json` | 随包的 556 条示例归档 |
| `./downloads/<账号>/video/` | 下载的 `.mp4` |
| `./downloads/<账号>/audio/` | 下载的 `.mp3` |
| `./downloads/<账号>/images/` | 下载的图片 |

用 `SUGARSCRAPER_HOME` 改应用目录、`SUGARSCRAPER_DOWNLOADS` 改下载目录；命令行里 `-o` 覆盖单账号目录。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| 每次都要登录 | 先在 Firefox 登录 Instagram，再 `sugar login`；Firefox 运行时 cookie 库可能被锁，关掉它或用 `sugar login --force` |
| 勾了 **Also collect posts** 却“没新东西” | 现在会扫完整条时间线，给它更多滚动（`--max-scrolls 200`），看日志里的 `Found N new link(s)`；为 0 也可能是该账号确实没有 `/p/` 帖子 |
| 图片模式“0 photo(s)” | 该帖没有可读的图片数据（已删/受限）。直接对该帖 URL 再试一次；仍失败多半是会话过期 |
| `There is no video in this post` | 图片帖的正常现象。界面会自动改走图片；命令行用 `--images` 或 `--both` |
| 日期是 `unknown` 或列表很短 | `sugar scrape --debug` 会打印解析结果；`~` 表示由 shortcode 反推 |
| 采集到 0 条 | 该账号可能没有 Reels，或 Instagram 改了结构；试 `browser-snippet.js`，若它也是 0，手动打开确认 |
| 安装包一闪而过、没有日志 | 你是在 OneDrive 同步目录里运行的；复制到“下载”再运行 |
| 启动时提示找不到 Python | 安装目录被删/移动了；重新装到 `%LOCALAPPDATA%\Programs\sugarScraper` 这类稳定路径 |

## 许可

本仓库**新增的部分使用 MIT 许可证**，见 [LICENSE](LICENSE)：帖子采集、图片下载、标签页界面、
明暗主题、发布日历、下载历史、安装包修复以及本文档。

上游项目（`lem0nbleach/sugar-scraper`）**没有许可证文件**，那部分代码仍由原作者保留所有权利；
本仓库不授予你单独再分发上游代码的权利，具体分界见 [NOTICE](NOTICE)。

如果上游之后加了许可证，他们写的那部分以其许可证为准。
