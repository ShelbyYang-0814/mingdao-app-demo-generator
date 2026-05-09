#!/usr/bin/env python3
"""
页面结构分析工具
用途：录制前分析所有涉及的工作表，确认默认视图、可见记录、唯一标识。
用法：将工作表 ID 填入 SHEETS 列表，运行。输出结果供设计 STEPS 使用。

前置条件：明道云 MCP 工具可用（get_record_list, get_worksheet_structure）
"""
import json

# ══════ 填写要分析的工作表 ══════
# (工作表名称, worksheet_id, 默认视图ID, 页面URL中的page_key)
SHEETS = [
    ("工作表名1", "worksheet_id_1", "view_id_1", "page_key_1"),
    ("工作表名2", "worksheet_id_2", "view_id_2", "page_key_2"),
]
# ════════════════════════════════


def analyze():
    print("=" * 60)
    print("页面结构分析指南")
    print("=" * 60)
    print()
    print("请在 Hermes Agent 中逐条执行以下 MCP 查询：")
    print()

    for name, wsid, view_id, key in SHEETS:
        print(f"─── {name} (page_key: {key}) ───")
        print()
        print("  [1] 查看工作表结构：")
        print(f"      get_worksheet_structure(worksheet_id=\"{wsid}\", responseFormat='json')")
        print()
        print("  [2] 查看默认视图的数据（确认哪些记录可见）：")
        print(f"      get_record_list(worksheet_id=\"{wsid}\", viewId=\"{view_id}\", pageSize=10, responseFormat='md')")
        print()
        print("  [3] 检查事项：")
        print("      - 默认视图名称和类型")
        print("      - 标题字段是什么（isTitle=true 的字段）")
        print("      - 默认视图中可见哪些字段列")
        print("      - 默认视图中实际可见几条记录")
        print("      - 每条记录的 rowId 是什么")
        print("      - 每条记录在表格中显示的唯一可读标识（标题字段的值）")
        print("      - 该标识是否唯一（不从在页面其他位置重复出现）")
        print()
        print("  [4] 记录结果到 config.py 注释：")
        print(f'      # {name} - 默认视图"全部"，可见X条记录，标题字段=xxx')
        print(f'      # 点击目标：唯一标识（rowId）')
        print()

    print("=" * 60)
    print("点击目标选择规则（硬性）：")
    print("  ✅ 选唯一标识（订单号、编号、QR码）")
    print("  ❌ 禁止用短文本（1-5字符，易匹配到面包屑/导航）")
    print("  ❌ 禁止用数字/金额（表格中可能格式化显示）")
    print()
    print("完成后将分析的结论写入 config.py 的 STEPS 注释和 RECORD_ROW_IDS。")
    print("=" * 60)


if __name__ == "__main__":
    analyze()
