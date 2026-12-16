# -*- coding: utf-8 -*-
"""通用断言：把常用校验封装成函数，用例里直接调用，失败信息更友好。"""
import re

from common.db import query_one, query_one_dict

# 落库校验只允许只读语句，防止 yaml（尤其未来由 LLM 生成的 yaml）注入 DROP/TRUNCATE/UPDATE
_READONLY_PREFIXES = ("SELECT", "SHOW", "DESC", "DESCRIBE", "EXPLAIN")


def assert_status_code(resp, expected: int):
    """断言 HTTP 状态码。"""
    assert resp.status_code == expected, (
        f"状态码不符: 期望 {expected}, 实际 {resp.status_code}, "
        f"响应: {resp.text[:200]}"
    )


def assert_json_value(resp, json_path: str, expected):
    """断言 JSON 字段值。json_path 用点号路径，如 'data.user.id'。

    字段不存在时直接报错，报错信息带完整路径方便定位。
    """
    node = resp.json()
    for part in json_path.split("."):
        if not isinstance(node, dict) or part not in node:
            raise AssertionError(f"JSON 路径不存在: {json_path}, 响应: {resp.text[:200]}")
        node = node[part]
    assert node == expected, f"字段 {json_path} 不符: 期望 {expected!r}, 实际 {node!r}"


def assert_contains(resp, text: str):
    """断言响应文本包含指定内容。"""
    assert text in resp.text, f"响应未包含 {text!r}, 实际: {resp.text[:200]}"


def assert_regex(resp, pattern: str):
    """断言响应文本匹配正则。"""
    assert re.search(pattern, resp.text), f"响应未匹配正则 {pattern!r}, 实际: {resp.text[:200]}"


def assert_max_time(resp, max_seconds: float):
    """断言请求耗时不超过上限。"""
    cost = resp.elapsed.total_seconds()
    assert cost <= max_seconds, f"响应耗时超限：上限 {max_seconds}s, 实际 {cost:.2f}s"


def assert_db_record(sql, params=None, expect=None):
    """落库校验：只允许只读 SQL，值必须用 %s 占位符绑定。

    支持三种写法（yaml 里都能用）:
        db_check: "SELECT id FROM users WHERE username = 'admin'"     # 仅兼容旧用例
        db_check: {sql: "SELECT id, username FROM users WHERE username = %s", params: [admin]}
        db_check:
          sql: "SELECT id, username FROM users WHERE username = %s"
          params: [admin]
          expect: {username: admin}     # 可选：按列名逐字段比对值

    expect 缺省时只断言「查得到记录」；写了就逐字段比对，字段不存在视为不符。
    """
    if isinstance(sql, dict):
        params = sql.get("params")
        expect = sql.get("expect", expect)
        sql = sql.get("sql", "")

    stmt = str(sql).lstrip()
    if not stmt.upper().startswith(_READONLY_PREFIXES):
        raise AssertionError(
            f"db_check 只允许只读 SQL（{', '.join(_READONLY_PREFIXES)}），拒绝执行: {stmt[:80]}"
        )

    if not expect:
        result = query_one(stmt, params)
        assert result is not None, f"数据库未查到记录：{stmt}"
        return

    row = query_one_dict(stmt, params)
    assert row is not None, f"数据库未查到记录：{stmt}"
    for field, want in expect.items():
        if field not in row:
            raise AssertionError(
                f"SQL 结果里没有字段 {field!r}（实际列: {', '.join(row)}），SQL: {stmt}"
            )
        got = row[field]
        assert got == want, f"字段 {field} 不符: 期望 {want!r}, 实际 {got!r}，SQL: {stmt}"
