# MoviePilot-Lite

从开源项目 [MoviePilot](https://github.com/jxxghp/MoviePilot)（jxxghp/MoviePilot，GPL-3.0）中
抽取出来的**精简版**：只保留当前实际在用的功能——

> 监控 `/DATA/Media/_incoming` → 识别（TMDB）→ 二级分类 → 按目录规则分流 →
> 改名 + 移动入库 → 外挂字幕配对 → 刮削 NFO/图片 → 通知 Jellyfin 刷新媒体库

原版的订阅、下载器、站点、通知渠道、AI Agent、Web 后台等都没有搬（当前也没在用）。

## 功能对照（原版有什么，这里就有什么）

| 功能 | 原版对应 | 本精简版 |
|---|---|---|
| 目录监控 | `monitor/`（watchfiles 实时监听） | 轮询 `download_path`，文件大小+mtime 连续 `stable_seconds` 秒不变才处理（忽略 `.tmp`/隐藏文件） |
| 文件名识别 | `core/meta` + `chain/media.py` | `parser.py`：字幕组 `[番名] [01v2]`、`SxxExx`、`1x02`、`第N集`、`EP/E`、`番名 - 01`、纯数字文件名（取所在目录名做番名） |
| TMDB 搜索/匹配 | `modules/themoviedb` | `tmdb.py` + `recognizer.py`（中文 zh-CN，标题相似度 + TMDB 相关性兜底） |
| 二级分类 | `category.yaml` + `CategoryHelper.get_category` | `category.py`：**匹配逻辑从原版 `modules/themoviedb/category.py` 原样移植**，`config/category.yaml` 与服务器上原版同一份文件 |
| 目录路由 | 「设定 → 目录」Directories | `config.yaml` 的 `directories`（字段名含义同原版），按顺序匹配 media_type / media_category；**匹配规则移植自原版 `helper/directory.py get_dir()`** |
| 重命名模板 | `MOVIE_RENAME_FORMAT` / `TV_RENAME_FORMAT` | `config.yaml` 中**原样照搬**原版两条模板（Jinja2 语法子集：`{{var}}`、`{% if var %}`） |
| 整理方式 | move / copy / link / softlink | move（同原版默认；目标同名同大小→跳过，不同→覆盖，即 `overwrite_mode=size`） |
| 外挂字幕 | `DEFAULT_SUB=zh-cn` 自动配对 | 同集号的 `.srt/.ass/.ssa/.sup` 自动移动到目标目录，命名为 `<视频名>.default.chi.zh-cn.<ext>`（繁体 → zh-tw） |
| 刮削 | `chain/media.py` + TMDB Scraper | `scraper.py`：`tvshow.nfo` / `season.nfo` / 单集 `.nfo` / 电影 `.nfo`（字段结构与原版产出一致）+ `poster.jpg`、`fanart.jpg`、`backdrop.jpg`、`thumb.jpg`、`landscape.jpg`、`logo.png`、`season01-poster.jpg`、`Season N/poster.jpg`、单集剧照 `.jpg` |
| 媒体库刷新 | 插件 `MediaServerRefresh` | `jellyfin.py`：整理完成后延迟 `refresh_delay` 秒调 `POST /Library/Refresh`（API Key 鉴权） |
| 整理历史 | Web「整理历史」 | `logs/history.jsonl` + `history` / `status` 命令 |
| 日志 | `app/log.py` | `logger.py`：格式 `[时间] [INF/WRN/ERR] [模块] 消息`，`logs/moviepilot_lite.log` 按大小轮转；输出到控制台（systemd 下进 journal） |
| Web 后台 | 3000 端口 Web 后台（登录 + 设定 + 分类策略 + 状态） | `web.py`：`/` 状态页（目录配置 / 整理历史 / 实时日志，15s 自动刷新）、`/settings` 设置页（可在网页里改 config.yaml 的全部配置：TMDB/代理/重命名模板/目录配置增删改/覆盖模式/Jellyfin/日志/Web，保存后一键重启生效）、`/category` 分类策略编辑（category.yaml）、`/restart` 重启、`/icon.png`、`/api/status`、`/healthz`。可选访问密码 `settings.web.password`（留空则免登录，同原版可设密码） |
| 常驻服务 | Docker 容器（CasaOS 应用卡片） | Docker 容器 `moviepilot-lite` + CasaOS compose（`/var/lib/casaos/apps/moviepilot-lite/docker-compose.yml`，含图标与 x-casaos 元数据），也提供 systemd 单元备用 |

## 目录结构

```
moviepilot-lite/
├── config/
│   ├── config.yaml          # 主配置（原版 settings 用到的项 + Directories + Jellyfin）
│   └── category.yaml        # 二级分类策略（与 MoviePilot 原版同一份文件）
├── moviepilot_lite/
│   ├── __main__.py          # 命令行：run / once / status / test / history
│   ├── config.py            # 配置加载与校验
│   ├── logger.py            # 日志（格式同原版）
│   ├── template.py          # 重命名模板渲染（Jinja2 语法子集）
│   ├── parser.py            # 文件名解析
│   ├── tmdb.py              # TMDB API 客户端
│   ├── recognizer.py        # 识别匹配 + 目录路由（移植原版 get_dir 规则）
│   ├── category.py          # 二级分类（移植原版 CategoryHelper.get_category）
│   ├── transfer.py          # 改名/移动/字幕配对
│   ├── scraper.py           # NFO + 图片刮削
│   ├── jellyfin.py          # Jellyfin 刷新
│   ├── history.py           # 整理历史（jsonl）
│   └── monitor.py           # 目录监控 + 整理入库引擎
├── systemd/moviepilot-lite.service
├── scripts/install.sh       # 安装/升级脚本（/opt/moviepilot-lite）
├── tests/test_lite.py       # 单元测试
├── logs/                    # 运行时生成：moviepilot_lite.log、history.jsonl
└── requirements.txt         # 仅 PyYAML
```

## 部署（到服务器）

```bash
# 1. 服务器需要 python3 + PyYAML（Debian: apt install python3-yaml）
# 2. 把整个项目目录放到 /opt/moviepilot-lite（或 rsync 后执行安装脚本）
sudo bash scripts/install.sh

# 3. 编辑 /opt/moviepilot-lite/config/config.yaml，填两个 key：
#      settings.tmdb_api_key      —— TMDB v3 API Key（32 位）
#      settings.jellyfin.apikey   —— Jellyfin 控制台 → API 密钥 新建（如 "MediaOrganizer"）
# 4. 自检
/usr/bin/python3 -m moviepilot_lite --config /opt/moviepilot-lite/config/config.yaml test
# 5. 启动
systemctl restart moviepilot-lite && systemctl status moviepilot-lite
```

## Web 后台（3000 端口）

| 页面 | 作用 |
|---|---|
| `/` | 状态：目录路由配置、最近整理记录、最近日志（15 秒自动刷新） |
| `/settings` | 设置：TMDB key/语言/域名、代理、重命名模板、`default_sub`、整理方式/覆盖模式、监控间隔/稳定秒数、视频/字幕后缀、Jellyfin 开关/地址/API Key/刷新延迟、**目录配置表格（增删改、排序、媒体类型/类别、监控方式、重命名/刮削/通知开关）**、Web 端口/访问密码、日志级别/轮转。保存写入 `config.yaml`（旧文件备份 `config.yaml.bak`），点「立即重启服务生效」重启容器 |
| `/category` | 分类策略：直接编辑 `category.yaml`（YAML 校验后保存） |

`settings.web.password` 留空 = 不用登录（局域网自用）；填了则所有页面需要 HTTP Basic 登录（用户名任意，密码为该值）。

## 日常命令

```bash
systemctl status moviepilot-lite                     # 服务状态
journalctl -u moviepilot-lite -f                     # 实时日志（systemd 捕获的标准输出）
tail -f /opt/moviepilot-lite/logs/moviepilot_lite.log  # 日志文件（轮转保留 7 份）
python3 -m moviepilot_lite --config /opt/moviepilot-lite/config/config.yaml status   # 配置与最近整理记录
python3 -m moviepilot_lite --config /opt/moviepilot-lite/config/config.yaml history  # 整理历史
python3 -m moviepilot_lite --config /opt/moviepilot-lite/config/config.yaml once     # 立即整理一遍
```

## 说明与取舍

- 只支持 `transfer_type: move`、`renaming: true`；`overwrite_mode` 支持 `size`（默认，同原版配置）和 `never`。
- 消息通知字段 `notify` 保留在配置里（同原版字段），但精简版没有通知渠道，不做发送。
- `monitor_mode` 保留为配置项，精简版统一用轮询实现（文件稳定判定，效果等同原版目录监控）。
- 识别不到 TMDB 的文件会留在待整理目录并记 WRN 日志；文件有变化会自动重试；网络/代理故障会自动重试不丢文件。
- 整理(入库)成功后写入 `logs/history.jsonl` 并触发 Jellyfin 刷新。

## 许可

本项目代码/配置大量来自 [jxxghp/MoviePilot](https://github.com/jxxghp/MoviePilot)（GPL-3.0）——
包括 `category.yaml`、重命名模板、`CategoryHelper.get_category` / `DirectoryHelper.get_dir` 匹配逻辑、
NFO 字段结构、日志格式等。依 GPL-3.0 要求，本精简版同样以 **GPL-3.0** 授权，仅供个人自用。
