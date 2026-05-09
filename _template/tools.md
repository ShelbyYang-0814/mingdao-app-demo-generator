# mingdao-app-demo-generator 工具链

本项目依赖的工具分三层：Python 引擎层、系统合成层、MCP 分析层。

---

## 1. Python 层（录制引擎）

| 工具 | 用途 | 备注 |
|------|------|------|
| `playwright` | 浏览器自动化 — 登录、导航、点击、滚动、录屏 | 核心依赖，**必须用 Hermes venv 的 Python3**（系统 Python 3.9 有 EPIPE bug） |
| `edge-tts` | 文本转语音 — 生成旁白音频 | 声音 `zh-CN-XiaoxiaoNeural`，每段旁白独立生成 mp3。超时重试 3 次 |
| `asyncio` | 异步执行框架 | 标准库 |
| `subprocess` | 调用外部命令（FFmpeg） | 标准库 |
| `json` | 配置文件解析 | 标准库 |
| `pathlib` | 路径管理 | 标准库 |

安装：

```bash
~/.hermes/hermes-agent/venv/bin/python -m pip install playwright edge-tts
~/.hermes/hermes-agent/venv/bin/python -m playwright install chromium
```

Playwright 浏览器安装到 `~/Library/Caches/ms-playwright/`。

---

## 2. 系统层（合成 + 分析）

| 工具 | 用途 | 备注 |
|------|------|------|
| `ffmpeg-full` | 视频合成 — clip 拼接、BGM 混音（amix）、MP4 编码 | macOS **必须装 ffmpeg-full**（Homebrew keg-only 公式），普通 ffmpeg 缺 libfreetype/libass 字幕滤镜 |
| `SoundHelix` | 默认背景音乐 | 项目内置（`bgm.mp3`），自动循环到 TTS 总时长，音量 0.03。可替换为自定义 BGM |
| `PIL` / `pillow` | 截图分析（SPA 首帧白屏检测） | 区分登录页 vs SPA 加载白屏，按蓝色像素占比判定 |

ffmpeg-full 安装：

```bash
brew install libass
brew install ffmpeg-full
brew unlink ffmpeg
brew link ffmpeg-full
```

验证字幕滤镜可用：

```bash
ffmpeg -filters | grep -E "drawtext|subtitles"
```

BGM 处理链路：

```
原始 BGM（电平低，mean -25.3dB）
  → volume=4.0 预放大 12dB
  → 循环到 TTS 总时长
  → BGM_VOLUME（默认 0.03）混入
  → amix=inputs=2:duration=first:normalize=0（禁止自动归一化）
```

---

## 3. MCP 层（前置分析）

录制前通过 Hermes 的明道云 HAP MCP 工具获取应用结构。这些工具不在 engine.py 中调用，在 Phase 1 分析阶段通过 Hermes Agent 的 MCP 接口使用：

| MCP 工具 | 用途 | 阶段 |
|----------|------|------|
| `get_app_info` | 获取应用名称、图标、分组结构（sections + items） | Phase 1 |
| `get_app_worksheets_list` | 获取所有工作表字段明细（responseFormat='json'） | Phase 1 |
| `get_worksheet_structure` | 每个工作表的字段、视图、图表、关联关系 | Phase 1 |
| `get_workflow_list` | 工作流列表 | Phase 1 |
| `get_process_structure` | 工作流节点详情 | Phase 1 |
| `get_role_list` | 角色权限 | Phase 1 |
| `get_record_list` | 检查示例数据、确认默认视图可见记录和 rowId | Phase ①/③ |
| `batch_create_records` | 新建演示数据（数据不完整时通过 MCP 创建，不靠浏览器填表单） | Phase ③ |

---

## 4. 项目内工具脚本

| 脚本 | 位置 | 用途 |
|------|------|------|
| `engine.py` | 根目录 | 共用录制引擎（login、TTS、click_by_text、record_with_clicks、compose_video） |
| `validate_config.py` | `_template/` | 格式校验 — 检查 STEPS 是否为 tuple、PAGES 是否为 dict、旁白索引是否越界 |
| `inspect_dashboard.py` | `_template/` | 驾驶舱图表探查 — 用 Playwright 分析页面 canvas/SVG/chart 元素位置和尺寸 |
| `page_analysis_guide.py` | `_template/` | 工作表结构分析指南 — 输出 MCP 查询指令 |

---

## 5. config.py 可配置项

| 配置项 | 类型 | 说明 |
|--------|------|------|
| `APP_ID` | str | 明道云应用 ID |
| `BASE_URL` | str | 明道云 HAP 地址（默认 `https://www.mingdao.com`） |
| `OUT_DIR` | Path | 输出目录（默认 `Path(__file__).parent`） |
| `LOGIN_PHONE` | str | 登录手机号（录制时填入，用完清除） |
| `LOGIN_PASSWORD` | str | 登录密码（录制时填入，用完清除） |
| `BGM_PATH` | str（可选） | 自定义背景音乐路径 |
| `BGM_VOLUME` | float | 背景音乐音量（0.0-1.0，默认 0.03） |
| `PAGES` | dict | 页面 URL 映射（key → 完整 URL） |
| `NARRATIONS` | list[str] | 旁白文案列表 |
| `STEPS` | list[tuple] | 执行步骤 `(旁白索引, page_key, action)` |
| `RECORD_ROW_IDS` | dict | 点击目标文本到 rowId 的降级映射 |

---

## 6. 运行环境要求

```
Python:  ~/.hermes/hermes-agent/venv/bin/python3（≥ 3.9）
OS:      macOS（Playwright Chromium + FFmpeg）
网络:    明道云 HAP 可访问（api2.mingdao.com，Clash 中加 DIRECT 直连规则）
```

**为什么不能用系统 Python 3.9？** Playwright 异步管道在系统 Python 3.9 下写入失败（EPIPE），Hermes venv 的 Python3 不受影响。分析类脚本（inspect_dashboard.py、page_analysis_guide.py）也必须用 Hermes venv 运行。
