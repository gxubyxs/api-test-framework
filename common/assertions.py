# -*- coding: utf-8 -*-
"""通用断言：把常用校验封装成函数，用例里直接调用，失败信息更友好。"""
import re
from common.db import query_one

def assert_db_record(sql):
    result = query_one(sql)
    assert result is not None,f"数据库未查到记录：{sql}"


def assert_status_code(resp, expected: int):
    """断言 HTTP 状态码。"""
    assert resp.status_code == expected, (
        f"状态码不符: 期望 {expected}, 实际 {resp.status_code}, "
        f"响应: {resp.text[:200]}"
    )


def assert_json_value(resp, json_path: str, expected):
    """断言 JSON 字段值。json_path 用点号路径，如 'data.user.id'。

    返回值时字段不存在直接报错，报错信息带完整路径方便定位。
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
def assert_max_time(resp,max_seconds:float):
    """断言请求耗时不超过上限。"""
    cost = resp.elapsed.total_seconds()
    assert cost <= max_seconds, f"响应耗时超限：上限{max_seconds}s,实际{cost:.2f}s"
