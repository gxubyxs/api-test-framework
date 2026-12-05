# -*- coding: utf-8 -*-
"""代码直写用例示例：适合逻辑复杂、不适合 yaml 描述的场景。"""
import pytest

from common import assertions


@pytest.mark.regression
def test_get_headers_echo(client):
    """GET /headers 会回显请求头，校验自定义头被带上。"""
    resp = client.get("/headers", headers={"X-Custom": "pytest"})
    assertions.assert_status_code(resp, 200)
    assertions.assert_json_value(resp, "headers.X-Custom", "pytest")


@pytest.mark.regression
def test_delete_method(client):
    """DELETE 请求正常返回 200。"""
    resp = client.delete("/delete")
    assertions.assert_status_code(resp, 200)
