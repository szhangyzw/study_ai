import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
WORKBOOK = ROOT / "初三化学学习档案_暑假化学.xlsx"
OUTPUT = ROOT / "web_data" / "chemistry_data.json"


def rows(ws):
    headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
    for r in range(2, ws.max_row + 1):
        record = {headers[c - 1]: ws.cell(r, c).value for c in range(1, ws.max_column + 1)}
        if any(v not in (None, "") for v in record.values()):
            yield record


def clean(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value)


def main():
    wb = load_workbook(WORKBOOK, data_only=False)
    detail = list(rows(wb["08_全题判定明细"]))
    task_rows = list(rows(wb["05_复习任务清单"]))
    results = Counter(clean(r["判定结果"]) for r in detail)

    wrong = [r for r in detail if clean(r["判定结果"]) == "核对错误"]
    cards = []
    for r in wrong:
        cards.append({
            "id": clean(r["判定编号"]), "source": clean(r["资料编号"]),
            "location": clean(r["题号/位置"]), "type": clean(r["题型"]),
            "module": clean(r["一级知识模块"]), "point": clean(r["二级知识点"]),
            "student": clean(r["学生答案/表现"]), "key": clean(r["正确答案/关键点"]),
            "cause": clean(r["错因（仅错误）"]), "note": clean(r["判定依据/备注"]),
        })

    module_count = Counter(c["module"] for c in cards)
    modules = [{"name": name, "wrong": count} for name, count in module_count.most_common()]
    tasks = []
    for i, r in enumerate(task_rows):
        tasks.append({
            "id": clean(r["错题编号"]) + "-" + str(i + 1),
            "type": clean(r["任务类型"]), "point": clean(r["知识点"]),
            "instruction": clean(r["具体任务"]), "status": clean(r["完成情况"]) or "未完成",
            "note": clean(r["家长备注"]),
        })

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "summary": {"total": len(detail), "correct": results["核对正确"], "wrong": results["核对错误"], "blank": results["未作答"], "uncertain": results["无法可靠判定"]},
        "error_cards": cards,
        "tasks": tasks,
        "modules": modules,
        "source": "初三化学学习档案_暑假化学.xlsx",
    }
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Exported {len(cards)} error cards and {len(tasks)} tasks to {OUTPUT}")


if __name__ == "__main__":
    main()
