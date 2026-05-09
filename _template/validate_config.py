#!/usr/bin/env python3
"""
配置格式校验脚本 — record_demo.py 启动前自动执行。
检查 config.py 是否匹配 engine.py 的期望格式。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def validate(config):
    errors = []

    # === 必需字段 ===
    for attr in ("APP_ID", "BASE_URL", "NARRATIONS", "PAGES", "STEPS", "RECORD_ROW_IDS"):
        if not hasattr(config, attr):
            errors.append(f"config 缺少必需字段: {attr}")

    if errors:
        _fail(errors)

    nr = config.NARRATIONS
    pg = config.PAGES
    st = config.STEPS
    rids = getattr(config, "RECORD_ROW_IDS", {})

    # === NARRATIONS: list of strings ===
    if not isinstance(nr, list):
        errors.append(f"NARRATIONS 应为 list，实际: {type(nr).__name__}")
    elif not all(isinstance(n, str) for n in nr):
        errors.append("NARRATIONS 中存在非 str 元素")
    else:
        print(f"  ✓ NARRATIONS: {len(nr)} 段旁白")

    # === PAGES: dict of str → str ===
    if not isinstance(pg, dict):
        errors.append(f"PAGES 应为 dict，实际: {type(pg).__name__}（不是 list of tuples）")
    elif not all(isinstance(k, str) and isinstance(v, str) for k, v in pg.items()):
        errors.append("PAGES 中存在非 str 的 key 或 value")
    else:
        print(f"  ✓ PAGES: {len(pg)} 个页面")

    # === STEPS: list of 3-tuples ===
    if not isinstance(st, list):
        errors.append(f"STEPS 应为 list，实际: {type(st).__name__}")
    else:
        for i, step in enumerate(st):
            # 检查是否是 tuple
            if not isinstance(step, tuple):
                errors.append(f"STEPS[{i}] 应为 tuple，实际: {type(step).__name__}。不要用 dict 格式。")
                continue
            if len(step) != 3:
                errors.append(f"STEPS[{i}] 应有 3 个元素 (nar_idx, page_key, action)，实际: {len(step)}")
                continue

            nar_idx, page_key, action = step

            # 检查 nar_idx
            if not isinstance(nar_idx, int):
                errors.append(f"STEPS[{i}].nar_idx 应为 int，实际: {type(nar_idx).__name__}")
            elif nar_idx < 0 or nar_idx >= len(nr):
                errors.append(f"STEPS[{i}].nar_idx={nar_idx} 超出 NARRATIONS 范围 (0-{len(nr)-1})")

            # 检查 page_key
            if page_key is not None:
                if not isinstance(page_key, str):
                    errors.append(f"STEPS[{i}].page_key 应为 str 或 None，实际: {type(page_key).__name__}")
                elif page_key not in pg:
                    errors.append(f"STEPS[{i}].page_key='{page_key}' 不在 PAGES 中。可用 keys: {list(pg.keys())}")

            # 检查 action
            if action is not None:
                if not isinstance(action, tuple) or len(action) != 2:
                    errors.append(f"STEPS[{i}].action 应为 (type, target) 元组或 None，实际: {action}")
                else:
                    act_type, act_target = action
                    if act_type not in ("record", "chart", "view"):
                        errors.append(f"STEPS[{i}].action type='{act_type}' 无效，应为 record/chart/view")
                    elif act_type == "record" and not isinstance(act_target, str):
                        errors.append(f"STEPS[{i}].action target 应为 str（点击文本），实际: {type(act_target).__name__}")
                    elif act_type == "record" and act_target and act_target not in rids:
                        errors.append(f"STEPS[{i}].action target='{act_target}' 不在 RECORD_ROW_IDS 中。需要添加 rowId 映射。")

    # === RECORD_ROW_IDS: dict ===
    if not isinstance(rids, dict):
        errors.append(f"RECORD_ROW_IDS 应为 dict，实际: {type(rids).__name__}")

    # === 旁白长度预警（非阻断） ===
    step_types = {
        "app_desc": "应用说明/驾驶舱 (10-15s)",
        "dashboard": "应用说明/驾驶舱 (10-15s)",
    }
    last_was_list = False
    for i, step in enumerate(st):
        if not isinstance(step, tuple) or len(step) != 3:
            continue
        nar_idx, page_key, action = step
        text = nr[nar_idx] if nar_idx < len(nr) else ""
        
        if action and isinstance(action, tuple) and action[0] == "record":
            # 详情页
            if len(text) < 60:
                print(f"  ⚠ STEPS[{i}] 旁白{nar_idx} 仅 {len(text)} 字，详情页建议 ≥60 字")
        elif page_key and not action:
            # 列表页
            if len(text) < 40:
                print(f"  ⚠ STEPS[{i}] 旁白{nar_idx} 仅 {len(text)} 字，列表页建议 ≥40 字")

    if errors:
        _fail(errors)

    print("  ✓ STEPS: {} 个步骤".format(len(st)))
    print("  ✅ 所有检查通过")
    return True


def _fail(errors):
    print("\n❌ 配置校验失败：")
    for e in errors:
        print(f"  - {e}")
    sys.exit(1)


if __name__ == "__main__":
    import config as _cfg

    validate(_cfg)
