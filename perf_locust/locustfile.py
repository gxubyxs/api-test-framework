# -*- coding: utf-8 -*-
"""Locust 压测示例脚本（扩展入口，按需启动）。

运行:
    locust -f perf_locust/locustfile.py --host https://httpbin.org
然后浏览器打开 http://localhost:8089 配置并发数；
无界面模式:
    locust -f perf_locust/locustfile.py --host https://httpbin.org \
           --headless -u 10 -r 2 -t 30s
"""

import uuid

from locust import HttpUser, between, task


class ApiUser(HttpUser):
    """模拟一个用户：在 host 上随机访问接口。"""

    wait_time = between(0 ,0)  # 每次操作间隔 1~3 秒

    @task(3)  # 权重 3，访问更多
    def register(self):
        """注册：用户名每次随机，避免重复注册撞 409。"""
        username = "load_" + uuid.uuid4().hex[:11]
        self.client.post(
            "/api/register",
            json={
                "username": username,
                "password": "pass1234",
                "email": username + "@Example.com",
            },
            name = "/api/register",
        )


    def on_start(self):
        """每个虚拟用户启动时登录一次，拿token"""
        resp = self.client.post(
            "/api/login",
            json={"username": "tester01","password": "pass1234"},
            name="/api/login",
        )
        self.token = resp.json()["data"]["token"]

    @task(2)
    def get_profile(self):
        """带 token 查资料"""
        self.client.get(
            "/api/user/profile",
            headers={"Authorization":self.token},
            name="/api/user/profile",
        )