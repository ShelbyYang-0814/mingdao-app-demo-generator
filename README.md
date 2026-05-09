# mingdao-app-demo-generator — 项目回顾

> 项目周期：2026-05-06 ～ 2026-05-09
> 执行人：Hermes + Shelby 协作

## 项目目标

解放明道云销售做应用 Demo 演示的人力成本。输入 appId → 自动爬取结构 → 分析业务逻辑 → 生成带旁白+背景音乐的操作演示 MP4 视频。一个应用从零到出片，不再需要手动录屏+配音+剪辑。

## 最终方案

```
appId → MCP 爬取结构 → Phase 1 分析报告
       → Phase 2 写 config.py（PAGES/NARRATIONS/STEPS）
       → Phase 3 录制（engine.py 驱动 Playwright）
            ├── TTS 生成（edge-tts）
            ├── 自动登录（独立 page 架构，登录不出镜）
            ├── 逐步骤录制（导航→点击→详情滚动→图表交互）
            └── 时间对齐（旁白覆盖操作耗时）
       → Phase 4 FFmpeg 合成（clip 分割→拼接→BGM 混音→MP4）
```

## 技术架构

```
engine.py（共用引擎）          _template/（每个新应用复制）
├── do_login_setup()           ├── config.py    ← 唯一需要改的文件
├── gen_tts_all()              ├── record_demo.py ← 3行入口，不改
├── click_by_text()            ├── validate_config.py（格式校验）
├── record_with_clicks()       ├── inspect_dashboard.py（图表探查）
│   ├── 导航（seg_start重置）  └── page_analysis_guide.py（结构分析）
│   ├── record 动作（点击+详情滚动）
│   └── chart 动作（点击+下钻+查看原始数据）
└── compose_video()
    ├── clip 分割（-ss -t）
    ├── BGM 预放大→循环→混音（amix normalize=0）
    └── 最终编码 MP4
```

## 项目结构

```
mingdao-app-demo-generator/
├── engine.py                     # 共用录制引擎（379行，所有应用共享）
├── _template/                    # 新应用模板
│   ├── config.py                 # 可配项：APP_ID/PAGES/NARRATIONS/STEPS/RECORD_ROW_IDS
│   ├── record_demo.py            # 入口（3行）
│   ├── validate_config.py        # 格式校验（tuple/dict/索引越界）
│   ├── inspect_dashboard.py      # 驾驶舱图表探查
│   ├── page_analysis_guide.py    # 工作表结构分析指南
│   ├── demo-script.md            # 剧本空白模板
│   └── tools.md                  # 工具链总览
├── AGENTS.md                     # Agent 指令集（8000+字规范）
├── README.md                     # 本文件
├── CHANGELOG.md                  # 变更日志
├── SNAPSHOT.md                   # 状态快照（收尾后删除）
└── docs/
    └── web-app-demo-recorder参考规范.md
```

## 踩坑日志（按严重程度排序）

| # | 问题 | 根因 | 解决方案 | 可复用？ |
|---|------|------|---------|---------|
| 1 | dispatchEvent 无法触发 G2 图表下钻 | G2 图表库忽略不可信 MouseEvent | 改用 Playwright `page.mouse.click()` 真实事件 | 是 → 已写入 skill |
| 2 | 导航加载白屏出现在视频开头 | SPA 渲染需要 0.5-2s，seg_start 在导航前设置 | seg_start 在 `wait_for_selector` 后重置，加载帧被 FFmpeg `-ss` 跳过 | 是 |
| 3 | 旁白播完画面还在滚动 | 旁白时长 < 操作总耗时 | 旁白最少字数 = 预估耗时×4×1.2，engine 自动计算 remaining 等待 | 是 |
| 4 | BGM 完全听不到 | 三重叠加：amix normalize=1 砍半 + SoundHelix 电平 -25.3dB + volume 过低 | normalize=0 + 预放大 4x + 音量逐级调优到 0.03 | 是 |
| 5 | 登录页出现在视频中 | 同一 page 完成登录+录制 | 不同 page 架构：登录 page 独立创建→关闭→新建录屏 page | 是 |
| 6 | click_by_text 点到面包屑/导航标题 | 短文本匹配到非表格元素 | rowId 精确降级 + 详情面板打开验证 | 是 |
| 7 | macOS FFmpeg 缺字幕滤镜 | Homebrew 默认 ffmpeg 不带 libfreetype/libass | 装 ffmpeg-full（keg-only），brew link 替换 | 是 |
| 8 | 系统 Python 3.9 + Playwright EPIPE 崩溃 | 异步管道写入失败 | 统一用 Hermes venv 的 Python3 | 是 |
| 9 | 驾驶舱 static 无交互 | 只导航不点图表 | 三阶段图表交互：概览等待→点击下钻→hover toolbar 查看原始数据 | 是 |
| 10 | 详情滚动太快/弹回顶部 | instant 滚动看不到过程 + 弹回浪费底部子表展示 | 5s 顶部停留→两次 smooth 滚动→不弹回 | 是 |
| 11 | 字段 name 为空 | Codex 建表时跳过 name 参数 | 建表后验证 name 非空 | 是 → 已写入 mingdao-app-builder skill |
| 12 | Agent 凭记忆写 config 格式全错 | 没读 engine.py + 模板就动手 | 双门禁：读引擎+模板 → run validate_config | 是 → 已写入 AGENTS.md |

## 关键决策

| 决策点 | 选择 | 替代方案 | 原因 |
|--------|------|---------|------|
| 录制引擎架构 | 共用 engine.py + 每应用 config.py | 每应用独立脚本 | 修 bug 只改 engine.py，所有应用自动受益 |
| SPA 详情页导航 | click_by_text 点击列表行 | 直接 URL 导航 `app/{id}/{recordId}` | 明道云 SPA 不支持直链详情页，会只渲染列表 |
| 登录方案 | 独立 page 架构 | 同 page 登录+cookie复用 | Playwright 录屏按 page 独立，登录 page 关闭后视频被丢弃 |
| BGM 来源 | SoundHelix 自动循环 | 用户自选 BGM | 零版权风险，可配置替换 |
| TTS 引擎 | edge-tts（免费） | Azure TTS API（付费） | 无需 API Key，zh-CN-XiaoxiaoNeural 音质足够 |
| 字幕 | 暂时未实现 | — | 优先级低于核心录制功能 |
| Agent 协作 | Hermes 做分析+规范设计，Codex 辅助搭建 | Hermes 全包 | 各有优势，但规范统一写在 AGENTS.md |

## 引擎能力清单

| 模块 | 状态 | 说明 |
|------|------|------|
| 明道云自动登录 | ✅ | #txtMobilePhone + input.passwordIcon + span.btnForLogin |
| 记录点击 | ✅ | click_by_text 四级降级（editableCell → 通用标签 → 表格行 → TreeWalker） |
| 详情页平滑滚动 | ✅ | 5s 顶部停留 → smooth×2 → 不弹回 |
| 驾驶舱图表交互 | ✅ | 探查→点击→toolbar→查看原始数据→跳过 |
| 时间对齐 | ✅ | seg_start 导航后重置，elapsed 计算剩余等待 |
| TTS 生成 | ✅ | edge-tts zh-CN-XiaoxiaoNeural，3 次重试 |
| FFmpeg 合成 | ✅ | clip 分割+拼接+BGM 混音+MP4 编码 |
| 格式校验 | ✅ | validate_config.py 自动拦截 tuple/dict/索引错误 |
| BGM 可配置 | ✅ | BGM_PATH + BGM_VOLUME（默认 0.03） |
| 字幕烧录 | ❌ | ffmpeg-full 已装，待实现 |

## 验证通过的应用

- **MEGA CRM**（appId: 87236320-618e-413d-a02a-e64e6173e13d）— 全流程验证，多次迭代至用户满意
- **F【扫码】生产条码执行**（appId: 7bc7a624）— rowId 降级机制验证通过

## 维护备忘

- **Skill 同步需保持**：此项目的规范（录制流程、踩坑）已写入 `mingdao-app-demo-generator` skill。修改 engine.py 或 AGENTS.md 后需同步更新 SKILL.md
- **Codex 同步**：AGENTS.md 和 skill 需同步到 `~/.codex/skills/`（Codex 也参与部分录制工作）
- **ffmpeg-full**：macOS 环境依赖 keg-only 公式，系统更新后可能需要重新 link
- **Hermes venv**：engine.py 和所有分析脚本必须用 `~/.hermes/hermes-agent/venv/bin/python3` 运行

## 可复用资产

- **Skill**: `mingdao-app-demo-generator`（含完整规范、踩坑、模板）
- **Skill（关联同步）**: `mingdao-app-builder-v1`（录制规范中涉及 Codex 搭建的部分）
- **引擎代码**: `engine.py`（可直接用于其他 Web 应用的 Demo 录制，改登录逻辑即可）
- **模板体系**: `_template/` 可复制用于任何明道云应用
- **工具链文档**: `_template/tools.md`
