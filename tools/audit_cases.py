# -*- coding: utf-8 -*-
"""YAML 用例静态体检：在跑测试之前，先用一秒钟找出「注定无效」的用例。

为什么需要它：
数据驱动框架最危险的缺陷不是「用例失败」，而是「用例永远通过」。
YAML 里的键拼错一个字母，run_yaml_case 会静默跳过那条断言——
pytest 看到的是 pass，报告是全绿，而这条用例其实什么都没验证。
这类问题靠人眼审 YAML 是不可靠的，必须让工具守着。

检查项分两档：
  ERROR —— 用例无效或会误判，必须修（返回码 1）
  WARN  —— 写法有风险，建议改（不阻断）

用法：
    python tools/audit_cases.py                 # 检查 data/cases 下全部 yaml
    python tools/audit_cases.py path/to/x.yaml  # 检查指定文件
    python tools/audit_cases.py --strict        # WARN 也算失败，可用于 CI 门禁
"""
import argparse
import glob
import os
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_GLOB = os.path.join(ROOT, "data", "cases", "*.yaml")

# 用例结构的三层白名单。新增字段时必须同步改这里和 core/case_engine.py，
# 这个"要改两处"本身就是设计味道——但它至少让遗漏变成可见的错误。
TOP_KEYS = {"name", "tags", "request", "expected", "auth", "extract"}
REQUEST_KEYS = {"method", "path", "params", "json", "data", "headers"}
EXPECTED_KEYS = {
    "status_code", "contains", "json_path", "json_value",
    "regex", "max_time", "db_check",
}
# 真正会触发断言的键：json_value 只是 json_path 的附属，单独存在不起作用
ASSERTION_KEYS = EXPECTED_KEYS - {"json_value"}

errors = []
warns = []


def _rel(path):
    """尽量显示相对路径；跨盘符（Windows）时 relpath 会抛 ValueError，退回绝对路径。"""
    try:
        return os.path.relpath(path, ROOT)
    except ValueError:
        return path


def err(path, name, msg):
    errors.append((_rel(path), name, msg))


def warn(path, name, msg):
    warns.append((_rel(path), name, msg))


def check_case(path, idx, case):
    where = f"第 {idx} 条"
    if not isinstance(case, dict):
        err(path, where, f"不是一个映射（实际是 {type(case).__name__}），整条用例会被忽略")
        return

    name = case.get("name")
    label = name if isinstance(name, str) and name.strip() else where
    if not (isinstance(name, str) and name.strip()):
        err(path, where, "缺少 name（报告里无法定位到这条用例）")

    # 1. 未知 key：拼写错误的第一现场
    for k in case:
        if k not in TOP_KEYS:
            err(path, label, f"未知字段 '{k}'（顶层只允许 {sorted(TOP_KEYS)}），该字段会被静默忽略")

    req = case.get("request")
    if not isinstance(req, dict):
        err(path, label, "缺少 request 或类型不对，用例无法执行")
        return
    for k in req:
        if k not in REQUEST_KEYS:
            err(path, label, f"request 里未知字段 '{k}'，会被静默忽略（拼错 method 会退回默认 GET）")
    if "path" not in req:
        err(path, label, "request 缺少 path")
    if "method" not in req:
        warn(path, label, "request 未写 method，将默认 GET；若本意是 POST，会发出一个错误的请求")

    exp = case.get("expected")
    if not isinstance(exp, dict):
        err(path, label, "缺少 expected 或类型不对")
        return

    # 2. 最致命的一条：没有任何断言 = 永远通过
    hit = ASSERTION_KEYS & set(exp)
    if not hit:
        err(
            path, label,
            f"expected 里没有任何可识别断言（当前键: {sorted(exp) or '空'}）。"
            "这条用例会永远通过，等于没写",
        )
    for k in exp:
        if k not in EXPECTED_KEYS:
            err(path, label, f"expected 里未知字段 '{k}'，会被静默忽略——很可能就是它让用例变成空断言")

    # 3. json_value 单独存在没有意义；json_path 没有 json_value 则等价于断言 == None
    if "json_value" in exp and "json_path" not in exp:
        err(path, label, "写了 json_value 却没有 json_path，这个期望值不会生效")
    if "json_path" in exp and "json_value" not in exp:
        warn(path, label, "只有 json_path 没有 json_value：会断言该字段 == None，通常不是本意")

    if "status_code" in exp and not isinstance(exp["status_code"], int):
        warn(path, label, f"status_code 应为整数，当前是 {type(exp['status_code']).__name__}")


def check_file(path):
    with open(path, encoding="utf-8") as f:
        try:
            cases = yaml.safe_load(f)
        except yaml.YAMLError as e:
            err(path, "-", f"YAML 语法错误: {e}")
            return
    if not cases:
        warn(path, "-", "文件为空")
        return
    if not isinstance(cases, list):
        err(path, "-", "顶层必须是列表（每个元素一条用例）")
        return

    seen = {}
    for i, case in enumerate(cases, 1):
        check_case(path, i, case)
        if isinstance(case, dict):
            n = case.get("name")
            if isinstance(n, str):
                if n in seen:
                    err(path, n, f"name 与第 {seen[n]} 条重复，报告里会分不清是哪一条")
                seen[n] = i


def main():
    ap = argparse.ArgumentParser(description="YAML 用例静态体检")
    ap.add_argument("paths", nargs="*", help="要检查的 yaml 路径，默认 data/cases/*.yaml")
    ap.add_argument("--strict", action="store_true", help="把 WARN 也当作失败")
    args = ap.parse_args()

    files = args.paths or sorted(glob.glob(DEFAULT_GLOB))
    if not files:
        print("没有找到任何 yaml 用例文件")
        return 1

    total_cases = 0
    for p in files:
        check_file(p)
        with open(p, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        total_cases += len(data) if isinstance(data, list) else 0

    for path, name, msg in errors:
        print(f"ERROR  {path}  [{name}]  {msg}")
    for path, name, msg in warns:
        print(f"WARN   {path}  [{name}]  {msg}")

    print(
        f"\n扫描 {len(files)} 个文件 / {total_cases} 条用例："
        f"{len(errors)} 个 ERROR，{len(warns)} 个 WARN"
    )
    if errors or (args.strict and warns):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
