# -*- coding: utf-8 -*-
"""注册登录被测服务（mock）：纯标准库实现，不依赖任何第三方包。

启动:  python mock/mock_server.py
监听:  http://127.0.0.1:8000
接口:  POST /api/register  POST /api/login  GET /api/user/profile  POST /api/reset
"""
import json
import os
import re
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# 默认只听本机回环；设置环境变量 MOCK_HOST=0.0.0.0 可让局域网内其他地址访问（便于抓包）
HOST = os.environ.get("MOCK_HOST", "127.0.0.1")
PORT = int(os.environ.get("MOCK_PORT", "8000"))

USERS = {}    # username -> {"user_id", "password", "email"}
TOKENS = {}   # token -> username
_next_id = [1001]   # 用列表装，才能在函数里改

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]+$")

def _seed():
    """预置一个账号，供「登录失败」类用例使用。"""
    USERS["tester01"] = {
        "user_id": 1001,
        "password": "pass1234",
        "email": "tester01@example.com",
    }

def _check_register(body):
    """按文档顺序校验，返回 (http, code, msg) 或 None 表示通过。"""
    username = body.get("username")
    password = body.get("password")
    email = body.get("email")

    if not username or not password:
        return 400, 40001, "参数缺失"
    if not (4 <= len(username) <= 16):
        return 400, 40002, "用户名长度不合法"
    if not USERNAME_RE.match(username):
        return 400, 40003, "用户名含非法字符"
    if not (6 <= len(password) <= 20):
        return 400, 40004, "密码长度不合法"
    if not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
        return 400, 40005, "密码强度不足"
    if email and "@" not in email:
        return 400, 40006, "邮箱格式不合法"
    if username in USERS:
        return 409, 40901, "用户名已存在"
    return None

class Handler(BaseHTTPRequestHandler):

    def _send(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return None

    def _route(self):
        return self.path.split("?")[0]

    def do_POST(self):
        body = self._body()
        if body is None:
            return self._send(400, {"code": 40001, "msg": "参数缺失", "data": None})
        route = self._route()
        if route == "/api/register":
            return self._register(body)
        if route == "/api/login":
            return self._login(body)
        if route == "/api/reset":
            return self._reset()
        return self._send(404, {"code": 40401, "msg": "接口不存在", "data": None})

    def do_GET(self):
        if self._route() != "/api/user/profile":
            return self._send(404, {"code": 40401, "msg": "接口不存在", "data": None})
        token = self.headers.get("Authorization")
        if not token:
            return self._send(401, {"code": 40103, "msg": "未登录", "data": None})
        username = TOKENS.get(token)
        if not username:
            return self._send(401, {"code": 40104, "msg": "登录已失效", "data": None})
        user = USERS[username]
        return self._send(200, {
            "code": 0, "msg": "ok",
            "data": {"user_id": user["user_id"], "username": username},
        })

    def _register(self, body):
        bad = _check_register(body)
        if bad:
            status, code, msg = bad
            return self._send(status, {"code": code, "msg": msg, "data": None})
        username = body["username"]
        _next_id[0] += 1
        USERS[username] = {
            "user_id": _next_id[0],
            "password": body["password"],
            "email": body.get("email"),
        }
        return self._send(201, {
            "code": 0, "msg": "注册成功",
            "data": {"user_id": _next_id[0], "username": username},
        })

    def _login(self, body):
        username = body.get("username")
        password = body.get("password")
        if not username or not password:
            return self._send(400, {"code": 40001, "msg": "参数缺失", "data": None})
        user = USERS.get(username)
        if user is None:
            return self._send(401, {"code": 40101, "msg": "用户名或密码错误", "data": None})
        if user["password"] != password:
            return self._send(401, {"code": 40102, "msg": "用户名或密码错误", "data": None})
        token = "tk_%d_%s" % (user["user_id"], secrets.token_hex(4))
        TOKENS[token] = username
        return self._send(200, {
            "code": 0, "msg": "登录成功",
            "data": {"token": token, "user_id": user["user_id"]},
        })

    def _reset(self):
        """清空内存数据并重新预置，供自动化测试前初始化。"""
        USERS.clear()
        TOKENS.clear()
        _next_id[0] = 1001
        _seed()
        return self._send(200, {"code": 0, "msg": "reset ok", "data": None})

    def log_message(self, fmt, *args):
        print("[mock] %s" % (fmt % args), flush=True)

def main():
    _seed()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print("mock 服务已启动: http://%s:%d" % (HOST, PORT), flush=True)
    print("预置账号: tester01 / pass1234", flush=True)
    print("按 Ctrl+C 停止", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止", flush=True)

if __name__ == "__main__":
    main()