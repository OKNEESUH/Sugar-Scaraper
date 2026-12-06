# Sugar Scraper

一个窗口管一个 Instagram 账号：把 reels 和帖子爬进本地档案、看封面、把文件下到你找得到的地方。

> **基于 [`lem0nbleach/sugar-scraper`](https://github.com/lem0nbleach/sugar-scraper)。**
> 采集器、Firefox 登录态导入、档案格式和命令行来自 [@lem0nbleach](https://github.com/lem0nbleach)；
> 本仓库补上桌面界面和整个账号的内容。非官方分支，与原作者无隶属关系。

[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-FB7299)](LICENSE)
[![Release](https://img.shields.io/badge/release-0.2.14-FB7299)](CHANGELOG.md)

| 浅色 | 深色 |
| --- | --- |
| ![浅色主界面](docs/window-light.png) | ![深色主界面](docs/window-dark.png) |

![下载历史](docs/history.png)

## 能做什么

- **收集**：所有 reel，勾上「Also collect posts」连普通帖子和轮播一起收；按发布时间排序、
  去重、可重复跑。
- **查看**：列表 48x72 封面、右侧 260x400 预览、发布日历、输入即筛的搜索框。
- **下载**：视频 `.mp4`、音频 `.mp3`、帖子的每一张图（含轮播每一张）`.jpg`，
  分别落在 `downloads/<账号>/video|audio|images`。
- **记得**：下载过的内容和用过的账号都记着，第二次不用从零开始。

## 安装

### Windows 安装包（推荐）

从 [Releases](https://github.com/OKNEESUH/Sugar-scraper/releases/latest) 下载
`sugarScraper-Setup.exe` 双击安装。按用户安装到
`%LOCALAPPDATA%\Programs\sugarScraper`，不需要管理员权限，开始菜单会有 **Sugar Scraper**。

安装过程会准备一份私有 Python 环境：机器上已有 3.12 就直接复用，否则下载官方安装包
（带镜像回退），再装依赖和备用读取器用的 Playwright 浏览器。请从 `Downloads` 这类本地
目录运行安装包，放在 OneDrive 同步目录里可能被 Windows 拒绝创建临时目录。

### 便携 zip

解压后：

```bash
python -m pip install -r requirements.txt
python -m playwright install firefox
python -m sugarscraper.gui
```

### 从源码

```bash
git clone https://github.com/OKNEESUH/Sugar-scraper.git
cd Sugar-scraper
python -m venv .venv
.venv/Scripts/python -m pip install -e .
.venv/Scripts/python -m playwright install firefox
.venv/Scripts/sugar-gui
```

Linux 同理（`bin/sugar`、`bin/sugar-gui`，或用仓库里的 `nix develop`）。

## 第一次使用

1. 在 **ACCOUNT** 里填账号（或粘主页链接），回车或点 **Load**。
2. 点 **Sync**。想要图片帖，先勾 **Also collect posts**；第一次开这个选项会把整页滚一遍，
   确保更早的帖子也被收进来。
3. **Videos · N** / **Posts · N** 是两个标签页；可逐行勾选，也可 **Select videos** /
   **Select images** 整页选。
4. 在 **Download only** 里选模式，然后按主按钮；勾了混合内容时按钮会变成
   `Download video + images`。
5. **History** 看下载过的内容，**Calendar** 看哪些日子发过帖，**Recent** 找回用过的账号。

## 下载模式

| 模式 | 保存内容 | 目录 |
| --- | --- | --- |
| Video | reel 的 `.mp4` | `downloads/<账号>/video/` |
| Audio | reel 的 `.mp3`（192 kbps） | `downloads/<账号>/audio/` |
| Images | 帖子的每张图、轮播每一张 | `downloads/<账号>/images/` |
| Video + images | 一次跑完上面两种 | 两个目录 |

reel 存视频、帖子存图片；即使模式选的是视频，帖子也只会存图片。Audio 是唯一不回退的模式。

## 画质

- **视频**：取 Instagram 提供的最大「分离视频+音频」组合，用内置 ffmpeg 合成 mp4。
  有 1080x1920 的 DASH 档时拿到的是 1080p，而不是预合并的 720p。
- **图片**：取页面公布的**最宽**候选，轮播一张通常是 3024 px 原图，不是 150 px 缩略图。
- **音频**：mp3 192 kbps。

## 下载历史

每次成功保存都会写进 `~/.sugar-scraper/data/history.json`（按账号、按模式）。下载过的行
日期前会有 ✓ 并变灰；再次勾选是允许的，按下下载时会先问你要不要重下；**History** 窗口
提供 *Download again / Open file / Open folder / Forget*。

同一份数据支撑命令行的 `sugar history` 与 `sugar download --force`。它只记录这个应用存过
什么，不会去扫下载文件夹。

## 搜索过的账号

**Load / Sync** 过的账号记在 `~/.sugar-scraper/data/searches.json`（最多 30 个，最近的在
前）。侧栏 **RECENT** 显示最近三个，一键切换；**Manage recent…** 打开完整列表，支持
*Use*、*✕*、*Clear all*。

## 命令行

```bash
sugar login                      # 复用 Firefox 里的 Instagram 登录态
sugar scrape --posts             # 收集所有 reel 和帖子
sugar sync                       # 收到已存在的链接就停
sugar run --posts -n 5           # 收新链接并下载 5 条
sugar download 1-5 --video       # 最新 5 条的视频
sugar download all --images      # 档案里所有帖子的图片
sugar download all --both        # 视频+图片一次跑完
sugar history --clear            # 清空该账号的下载历史
```

`--video` / `--audio` / `--images` 互斥，各自写进自己的目录；`--both` 是例外。

## 文件位置

| 路径 | 内容 |
| --- | --- |
| `~/.sugar-scraper/cookies.txt` | 从 Firefox 导入的会话（敏感） |
| `~/.sugar-scraper/data/<账号>/links.json` | 档案：shortcode、url、kind、发布时间 |
| `~/.sugar-scraper/data/history.json` | 下载历史 |
| `~/.sugar-scraper/data/searches.json` | 搜索过的账号 |
| `~/.sugar-scraper/thumbnails/` | 压缩封面（48x72 / 260x400） |
| `downloads/<账号>/video|audio|images/` | 下载的文件 |

## 性能

- 缩略图和预览在后台线程解码。556 行有真实封面时，渲染从**阻塞约 1.07 秒**降到
  **59 ms 返回**，封面随解码陆续贴上（最多 48 个并发，视口内优先）。
- 搜索框 120 ms 合并输入，连敲 5 个字符只重建一次列表。
- 刷新不再清空封面缓存，Sync 之后滚动不会重新解码整屏。
- 一批下载共用一个 Playwright 浏览器（每多一帖省约 2.4 秒），轮播图片 5 路并发。
- 明暗主题原地换色，约 50 ms。

## 限制与隐私

- Instagram 的服务条款禁止自动化抓取；请只用于自己拥有或获授权的账号，不要转发别人的内容。
- 档案、封面、历史和会话文件都留在本机；除 Instagram 外，只有你点 **Update** 时才会访问 GitHub。
- 会被限流。私有接口返回空体时应用会用真实浏览器读取页面自带的 JSON；连这个都失败时日志会
  明确说明，而不是假装存了文件。

## 故障排查

| 现象 | 处理 |
| --- | --- |
| `Log in, then return here and press Enter.` | 点 **Login** 完成登录再回来。 |
| `No cover saved yet` | 点 **Fetch previews** 或 **Fetch cover**。 |
| 下载显示 `0 file(s) saved` | 帖子可能是私密的或会话过期，重新 **Login** 再试。 |
| 安装包一闪而过、没有日志 | 从 `Downloads` 等本地目录运行，不要放在 OneDrive 目录。 |
| `Python Launcher ... No Python at ...` | 安装目录被移动或清理了，覆盖安装一次。 |

## 目录结构

```
sugarscraper/      采集、下载、档案、历史、搜索记录、Tk 界面
installer/         Inno Setup 脚本与 Python 引导
worker/            可选的 Cloudflare Workers 共享 feed
feeds/             可作离线种子的已发布档案
tests/             离线单元测试（42 条）
docs/              README 用截图
```

## 致谢与许可

- 原项目：[lem0nbleach/sugar-scraper](https://github.com/lem0nbleach/sugar-scraper)
- 本仓库新增部分：MIT（见 [`LICENSE`](LICENSE)）；上游代码没有许可证，权利归原作者，
  详见 [`NOTICE`](NOTICE)。
