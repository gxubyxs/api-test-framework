# -*- coding: utf-8 -*-
"""Locust 压测示例脚本（扩展入口，按需启动）。

运行（先启动 mock，压测时建议开 MOCK_QUIET=1 关掉访问日志）:
    locust -f perf_locust/locustfile.py --host http://127.0.0.1:8000
然后浏览器打开 http://localhost:8089 配置并发数；
无界面模式:
    locust -f perf_locust/locustfile.py --host http://127.0.0.1:8000 \
           --headless -u 10 -r 2 -t 30s

环境变量:
    MOCK_USER / MOCK_PASSWORD  登录账号，默认 tester01 / pass1234
"""
import os
import uuid

from locust import HttpUser, between, task

LOGIN_USER = os.environ.get("MOCK_USER", "tester01")
LOGIN_PASSWORD = os.environ.get("MOCK_PASSWORD", "pass1234")


class ApiUser(HttpUser):
    """模拟一个用户：在 host 上随机访问接口。"""

    # 真实的用户会思考：间隔 1~3 秒。设 0 会让 QPS 虚高、且把被测服务打满
    wait_time = between(1, 3)

    def on_start(self):
        """每个虚拟用户启动时登录一次，拿 token。"""
        with self.client.post(
            "/api/login",
            json={"username": LOGIN_USER, "password": LOGIN_PASSWORD},
            name="/api/login",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                # 不抛 KeyError 打断整个压测，标记失败并让后续任务跳过
                resp.failure(f"登录失败: {resp.status_code} {resp.text[:120]}")
                self.token = None
                return
            self.token = resp.json()["data"]["token"]

    @task(3)  # 权重 3，访问更多
    def register(self):
        """注册：用户名每次随机，避免重复注册撞 409。"""
        username = "load_" + uuid.uuid4().hex[:11]
        with self.client.post(
            "/api/register",
            json={
                "username": username,
                "password": LOGIN_PASSWORD,
                "email": username + "@example.com",
            },
            name="/api/register",
            catch_response=True,
        ) as resp:
            # 压测要能区分「服务出错」和「业务拒绝」，否则失败率永远是 0
            if resp.status_code not in (201, 400, 409, 429):
                resp.failure(f"注册异常: {resp.status_code} {resp.text[:120]}")

    @task(2)
    def get_profile(self):
        """带 token 查资料。"""
        if not self.token:
            return
        with self.client.get(
            "/api/user/profile",
            headers={"Authorization": self.token},
            name="/api/user/profile",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"查资料异常: {resp.status_code} {resp.text[:120]}")
