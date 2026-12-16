# -*- coding: utf-8 -*-
"""Open-Meteo 已知缺陷固化：每条用例都直接断言「正确的行为」。

现在跑必然失败，所以统一标 xfail(strict=False)：
- 缺陷还在 → xfailed，构建保持绿，但每次跑都能复现；
- 上游修好 → xpassed，测试报告里会多一条 XPASS，等于自动提醒去关单。

这样做的意义：缺陷单写在 markdown 里会过期，写成会跑的用例不会。

运行：pytest -m external testcases/test_openmeteo_defects.py -rx
详情见 docs/Open-Meteo-接口缺陷报告.md
"""
import json

import pytest
import allure

from common.http_client import HttpClient

BASE = "https://api.open-meteo.com/v1/forecast"
NORMAL = {"latitude": 52.52, "longitude": 13.41, "current": "temperature_2m"}

pytestmark = [pytest.mark.external, allure.feature("第三方接口 · 缺陷复现")]


@pytest.fixture(scope="module")
def api():
    c = HttpClient(retries=2, backoff=1.0)
    yield c
    c.close()


# ---------------- D-01 ----------------
@pytest.mark.xfail(reason="D-01 HEAD 的 Content-Length 恒为 8，与 GET 实际长度无关", strict=False)
def test_d01_head_content_length_should_match_get(api):
    """HEAD 的 Content-Length 必须等于对应 GET 的响应体长度。

    实际：200/400/404 全部返回 Content-Length: 8，而对应 GET 分别是 324 / 100 / 43 字节。
    影响：客户端用 HEAD 预判下载大小时会拿到错误的量级。
    """
    head = api.request("HEAD", BASE, params=NORMAL)
    body = api.request("GET", BASE, params=NORMAL)
    assert head.headers.get("Content-Length") == str(len(body.content))


# ---------------- D-02 ----------------
@pytest.mark.xfail(reason="D-02 POST 时 query 参数被静默丢弃，只回 415，不提示参数应放 body", strict=False)
def test_d02_post_with_query_should_be_explained(api):
    """同一组参数，GET 放 query 可用，POST 放 query 却被静默丢弃。

    实测：
      POST ?latitude=52.52&longitude=13.41&current=... → 415
        "Can't decode data without a content type"
      POST 带同值 JSON body                   → 400
        "Expected Array<Any> at 'latitude': ... but found number instead."
      POST 带数组 JSON body                   → 200（POST 其实是可用的）

    也就是说：POST 确实被支持，但 ① 文档只写了 GET；② query 参数被直接忽略，
    报错只说"没有 content type"，完全没提示"参数要放进 body、且必须是数组"；
    ③ 同一个参数 GET 收标量、POST 只收数组，接口没有说明。
    这不是"方法不支持"，而是契约没写清楚，且失败信息指不到正确方向。
    """
    resp = api.request("POST", BASE, params=NORMAL)
    # 正确做法二选一：要么明确 405（只支持 GET），要么 400 且说清"参数需放 JSON body 且为数组"
    if resp.status_code == 405:
        return
    assert resp.status_code == 400 and "body" in resp.text.lower(), (
        f"POST 带 query 返回 {resp.status_code}: {resp.text[:200]}，"
        "既不是 405，也没有指出参数应放 body"
    )


# ---------------- D-03 ----------------
@pytest.mark.xfail(reason="D-03 PUT/DELETE/PATCH 返回 404，而非 405", strict=False)
@pytest.mark.parametrize("method", ["PUT", "DELETE", "PATCH"])
def test_d03_other_methods_should_be_method_not_allowed(api, method):
    """不支持的 HTTP 方法应返回 405；返回 404 会让人以为路径写错了。

    更不一致的是：POST 能走到业务层（400），其余方法走不到（404），
    同一接口对"方法不支持"给出三种不同表现。
    """
    resp = api.request(method, BASE, params=NORMAL)
    assert resp.status_code == 405


# ---------------- D-04 ----------------
@pytest.mark.xfail(reason="D-04 空字符串参数报成「元素数量不一致」，错误指向错误方向", strict=False)
def test_d04_empty_param_should_report_empty_not_length_mismatch(api):
    """latitude 为空串时，错误应指出该参数为空/非法。

    实际：返回 "Parameter 'latitude' and 'longitude' must have the same number of
    elements"——用户明明传了 latitude，只是值为空，报错却让人去查"少传了参数"。
    推测根因：空串被解析成 0 个元素的数组。
    """
    resp = api.request("GET", BASE, params={"latitude": "", "longitude": 13.41,
                                            "current": "temperature_2m"})
    reason = resp.json().get("reason", "")
    assert "same number of elements" not in reason


# ---------------- D-05 ----------------
@pytest.mark.xfail(reason="D-05 未知参数被静默忽略，大小写错误时给出误导性报错", strict=False)
def test_d05_unknown_param_should_be_rejected(api):
    """未知参数应被拒绝或至少告警。

    实际：foo_bar=1 被静默忽略并返回 200；Latitude=52.52（大小写错误）同样被忽略，
    然后报 "元素数量不一致"——用户无从知道自己把参数名拼错了。
    """
    resp = api.request("GET", BASE, params={**NORMAL, "foo_bar": "1"})
    assert resp.status_code == 400


# ---------------- D-06 ----------------
@pytest.mark.xfail(reason="D-06 错误信息泄露内部类型签名，且不给出合法取值", strict=False)
def test_d06_error_message_should_not_leak_internal_types(api):
    """面向调用方的报错不该包含内部类型/框架细节。

    实际：current=not_a_var 返回
    "Cannot initialize SurfacePressureAndHeightVariable<VariableAndPreviousDay,
     VariableOrSpread<ForecastPressureVariable>, ForecastHeightVariable>
     from invalid String value not_a_var"
    既泄露实现结构，又没告诉用户合法值有哪些。
    """
    resp = api.request("GET", BASE, params={**NORMAL, "current": "not_a_var"})
    reason = resp.json().get("reason", "")
    assert "<" not in reason and "Variable" not in reason


# ---------------- D-07 ----------------
@pytest.mark.xfail(reason="D-07 错误响应体 JSON 字段顺序不稳定", strict=False)
def test_d07_error_body_field_order_should_be_stable(api):
    """同一个错误请求，响应体的字段顺序应保持一致。

    实际：连续 5 次同一请求，出现 {"error","reason"} 与 {"reason","error"} 两种顺序。
    影响：对响应体做哈希/签名/去重比对的客户端，会把同一个错误判成两次不同事件。
    """
    orders = set()
    for _ in range(5):
        resp = api.request("GET", BASE, params={"longitude": 13.41})
        orders.add(tuple(json.loads(resp.text).keys()))
    assert len(orders) == 1, f"观察到 {len(orders)} 种字段顺序: {orders}"


# ---------------- D-08 ----------------
@pytest.mark.xfail(reason="D-08 404 响应缺少 X-RateLimit-* 头", strict=False)
def test_d08_ratelimit_headers_should_present_on_404(api):
    """限流头应在所有响应上都存在，否则客户端无法统一维护配额状态。

    实际：200 与 400 都带 X-RateLimit-Remaining，唯独 404 不带。
    """
    resp = api.request("GET", "https://api.open-meteo.com/v1/nope")
    assert resp.status_code == 404
    assert "X-RateLimit-Remaining" in resp.headers


# ---------------- D-09 ----------------
@pytest.mark.xfail(reason="D-09 CORS 声明允许 POST，但 POST 用 query 调用必然失败且缺 Allow 头", strict=False)
def test_d09_cors_declared_methods_should_be_usable(api):
    """CORS 预检里声明允许的方法，调用方应能按最直觉的方式用起来。

    实际：access-control-allow-methods 列出 "GET, POST, OPTIONS"，但 POST 带 query
    返回 415；且所有 4xx 响应都不带 Allow 头，调用方拿不到"该用什么方法"的提示。
    浏览器侧不会在预检阶段报错，而是等到真正发 POST 才失败，排查成本更高。
    """
    pre = api.request("GET", BASE, params=NORMAL, headers={"Origin": "https://example.com"})
    allowed = pre.headers.get("Access-Control-Allow-Methods", "")
    post = api.request("POST", BASE, params=NORMAL)
    # 两种正确做法都算通过：要么 POST 按直觉可用，要么不要在 CORS 里声明 POST
    assert post.status_code < 400 or "POST" not in allowed


# ---------------- D-10 ----------------
@pytest.mark.xfail(reason="D-10 缺少 Cache-Control / ETag / Last-Modified", strict=False)
def test_d10_should_provide_cache_headers(api):
    """可缓存的业务数据应提供缓存语义，至少 Cache-Control 或 ETag。

    实际：Cache-Control / ETag / Last-Modified / Vary 全部缺失。
    影响：客户端与 CDN 无法做条件请求，只能每次全量拉取；对本就强调"低成本"的
    免费服务来说，这部分流量是自己浪费掉的。
    """
    resp = api.request("GET", BASE, params=NORMAL)
    assert any(h in resp.headers for h in ("Cache-Control", "ETag", "Last-Modified"))


# ---------------- D-11 ----------------
@pytest.mark.xfail(reason="D-11 响应只回显吸附后的坐标，不告知请求值", strict=False)
def test_d11_should_echo_requested_coordinates(api):
    """响应应能让人区分"我请求的坐标"与"实际使用的网格点"。

    实际：请求 52.52/13.41，响应只返回 52.512604/13.419517，没有 requested_* 之类的回显。
    坐标吸附本身是合理的（插值到 DEM 网格），但没有回显字段和偏移说明，
    做位置误差分析时无法判断偏差来源。属于文档/契约缺失，不是计算错误。
    """
    resp = api.request("GET", BASE, params=NORMAL)
    payload = resp.json()
    assert payload.get("latitude") == NORMAL["latitude"]


# ---------------- D-12 ----------------
@pytest.mark.xfail(reason="D-12 数值参数不去除首尾空格，带空格直接报类型错误", strict=False)
def test_d12_numeric_param_should_tolerate_whitespace(api):
    """数值参数应容忍首尾空格（多数框架会 trim 后再转换）。

    实际：forecast_days=" 3" → 400 "Expected Int at 'forecast_days':
    Data found at 'forecast_days' was not Int"，一个空格就让请求失败。
    从表格 / 表单复制粘贴时带空格是常态，这类输入在真实集成里很常见。
    """
    resp = api.request("GET", BASE, params={**NORMAL, "forecast_days": " 3"})
    assert resp.status_code == 200, f"带空格的数值参数被拒: {resp.text[:200]}"
