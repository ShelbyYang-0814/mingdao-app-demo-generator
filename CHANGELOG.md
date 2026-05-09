# 变更日志

## 2026-05-07 — 📸 快照（第四轮）
- 修复4个用户验收问题：页面加载等待 / 详情滚动通用检测 / 图表下钻fallback / 收款视图切换
- 新增：wait_for_selector 渲染等待、通用 scrollable 容器检测、图表dispatchEvent + "查看原始数据" fallback
- 新增：收款登记改为先切换"全部"视图再点击记录
- 修复：per-clip 去掉 `-shortest`，clip 文件名改为 step_idx 避免冲突
- 修复：compose 函数增加 ffmpeg 错误检查（跳过失败 clip）
- 合成：第二次录制全流程跑通，16 clip全部成功，输出 14MB MP4
- 遗留：字幕未实现、图表下钻不支持（驾驶舱G2图表）
- 待定：用户验收后更新 skill 模板 + AGENTS.md

## 2026-05-07 — 📸 快照（第三轮）
- 进度：全流程跑通，15步骤全部完成
- 修复：明道云表格适配（editableCellCon）、Modal选择器、图表事件序列、默认视图记录选择
- 遗留：字幕未实现、图表下钻待验证
- 规范：AGENTS.md 追加 Modal/表格/视图踩坑，详情面板规范更新
- 快照：SNAPSHOT.md 已更新

## 2026-05-06 — 📸 快照（第二轮）
- 进度：录制脚本 v9，全部改动已合并
- 改动：STEPS补全 + chart动作 + 手动登录 + 详情页滚动加强
- 遗留：需用户确认后做最终测试
- 快照：SNAPSHOT.md 已更新

## 2026-05-06 — 📸 快照
- 进度：MEGA CRM Demo 视频第一版录制完成（268s，15MB，H.264+AAC）
- 遗留：报价单详情画面缺 recordId、无字幕
- 快照：SNAPSHOT.md 已创建
