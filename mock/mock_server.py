# -*- coding: utf-8 -*-
"""注册登录被测服务（mock）：纯标准库实现，不依赖任何第三方包。

启动:  python mock/mock_server.py
监听:  http://127.0.0.1:8000
接口:  POST /api/register  POST /api/login  GET /api/user/profile  POST /api/reset

环境变量:
    MOCK_HOST         默认 127.0.0.1；改成 0.0.0.0 会暴露到局域网，务必同时设置 MOCK_RESET_TOKEN
    MOCK_PORT         默认 8000
    MOCK_RESET_TOKEN  设置后，/api/reset 必须带请求头 X-Reset-Token 才放行
    MOCK_MAX_USERS    内存用户上限，默认 5000（防压测把内存打满）
    MOCK_QUIET        设为 1 则不再逐条打印访问日志（压测时务必开启）
"""
import hmac
import json
import os
import re
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = os.environ.get("MOCK_HOST", "127.0.0.1")
PORT = int(os.environ.get("MOCK_PORT", "8000"))
RESET_TOKEN = os.environ.get("MOCK_RESET_TOKEN", "")
MAX_USERS = int(os.environ.get("MOCK_MAX_USERS", "5000"))
MAX_TOKENS = int(os.environ.get("MOCK_MAX_TOKENS", "10000"))
QUIET = os.environ.get("MOCK_QUIET", "") == "1"

MAX_BODY = 64 * 1024  # 单请求体上限，防止超大 body 打爆内存

USERS = {}    # username -> {"user_id", "password", "email"}
TOKENS = {}   # token -> username
_next_id = [1001]   # 用列表装，才能在函数里改

# ThreadingHTTPServer 每个请求一个线程，全局 dict 必须加锁：
# 「查重 + 写入」不做成原子操作时，并发同名注册会双写。
_LOCK = threading.Lock()

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]+$")


def _seed():
    """预置一个账号，供「登录失败」类用例使用。调用方需已持锁或处于单线程阶段。"""
    USERS["tester01"] = {
        "user_id": 1001,
        "password": "pass1234",
        "email": "tester01@example.com",
    }


def _check_register(body):
    """按文档顺序校验，返回 (http, code, msg) 或 None 表示通过。调用方需已持锁。"""
    username = body.get("username")
    password = body.get("password")
    email = body.get("email")

    if not username or not password:
        return 400, 40001, "参数缺失"
    if not isinstance(username, str) or not isinstance(password, str):
        return 400, 40001, "参数类型错误"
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
    if len(USERS) >= MAX_USERS:
        return 429, 42901, "服务容量已满，请重启 mock 或调大 MOCK_MAX_USERS"
    return None


class Handler(BaseHTTPRequestHandler):

    def _send(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass  # 客户端提前断开（压测常见），不算服务端错误

    def _body(self):
        """读取并解析 JSON body，超限或格式错误返回 None。"""
        raw_len = self.headers.get("Content-Length")
        try:
            length = int(raw_len or 0)
        except (TypeError, ValueError):
            self._send(400, {"code": 40001, "msg": "Content-Length 非法", "data": None})
            return None
        if length > MAX_BODY:
            self._send(413, {"code": 41301, "msg": "请求体过大", "data": None})
            return None
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            body = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        # body 必须是对象，否则 body.get 会炸
        return body if isinstance(body, dict) else None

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
        with _LOCK:
            username = TOKENS.get(token)
            user = USERS.get(username) if username else None
        if not username:
            return self._send(401, {"code": 40104, "msg": "登录已失效", "data": None})
        if user is None:
            return self._send(401, {"code": 40104, "msg": "登录已失效", "data": None})
        return self._send(200, {
            "code": 0, "msg": "ok",
            "data": {"user_id": user["user_id"], "username": username},
        })

    def _register(self, body):
        with _LOCK:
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
            user_id = _next_id[0]
        return self._send(201, {
            "code": 0, "msg": "注册成功",
            "data": {"user_id": user_id, "username": username},
        })

    def _login(self, body):
        username = body.get("username")
        password = body.get("password")
        if not username or not password:
            return self._send(400, {"code": 40001, "msg": "参数缺失", "data": None})
        if not isinstance(username, str) or not isinstance(password, str):
            return self._send(400, {"code": 40001, "msg": "参数类型错误", "data": None})
        with _LOCK:
            user = USERS.get(username)
            if user is None:
                return self._send(401, {"code": 40101, "msg": "用户名或密码错误", "data": None})
            # 定长比较，避免按字节提前返回造成的时序差异
            if not hmac.compare_digest(user["password"], password):
                return self._send(401, {"code": 40102, "msg": "用户名或密码错误", "data": None})
            token = "tk_%d_%s" % (user["user_id"], secrets.token_hex(4))
            TOKENS[token] = username
            # token 无限累积会吃满内存，超限时淘汰最早签发的一批
            while len(TOKENS) > MAX_TOKENS:
                TOKENS.pop(next(iter(TOKENS)))
            user_id = user["user_id"]
        return self._send(200, {
            "code": 0, "msg": "登录成功",
            "data": {"token": token, "user_id": user_id},
        })

    def _reset_denied(self):
        """重置接口的访问控制：配置了 token 就校验 token，否则仅允许本机调用。"""
        if RESET_TOKEN:
            given = self.headers.get("X-Reset-Token", "")
            if hmac.compare_digest(given, RESET_TOKEN):
                return False
        client_ip = self.client_address[0] if self.client_address else ""
        return client_ip not in ("127.0.0.1", "::1", "localhost")

    def _reset(self):
        """清空内存数据并重新预置，供自动化测试前初始化。"""
        if self._reset_denied():
            return self._send(403, {"code": 40301, "msg": "无权重置（请设置 MOCK_RESET_TOKEN 并带上 X-Reset-Token）", "data": None})
        with _LOCK:
            USERS.clear()
            TOKENS.clear()
            _next_id[0] = 1001
            _seed()
        return self._send(200, {"code": 0, "msg": "reset ok", "data": None})

    def log_message(self, fmt, *args):
        if QUIET:
            return
        print("[mock] %s" % (fmt % args), flush=True)


def main():
    _seed()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print("mock 服务已启动: http://%s:%d" % (HOST, PORT), flush=True)
    print("预置账号: tester01 / pass1234", flush=True)
    if HOST not in ("127.0.0.1", "localhost"):
        print("⚠️  已监听非回环地址，局域网可访问；请设置 MOCK_RESET_TOKEN 保护 /api/reset", flush=True)
    if QUIET:
        print("已开启静默模式，不打印访问日志", flush=True)
    print("按 Ctrl+C 停止", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止", flush=True)


if __name__ == "__main__":
    main()
