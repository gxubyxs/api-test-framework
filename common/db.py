# -*- coding: utf-8 -*-
"""数据库连接：默认从环境变量读取，不要把真实密码写进代码。

连接按线程复用（pymysql 连接非线程安全，故用 threading.local），
每次使用前 ping 一次做存活探测，失效则重连，避免每条用例都走完整握手。
"""
import os
import threading

import pymysql

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "127.0.0.1"),
    "user": os.environ.get("DB_USER", "test_user"),
    "password": os.environ.get("DB_PASSWORD", "change_me"),
    "database": os.environ.get("DB_NAME", "test_db"),
    "charset": "utf8mb4",
    "autocommit": True,
    "connect_timeout": 3,
    # 必须显式设读/写超时：只有 connect_timeout 时，一条慢 SQL 能永久挂住，CI 会被拖到超时上限
    "read_timeout": int(os.environ.get("DB_READ_TIMEOUT", "10")),
    "write_timeout": int(os.environ.get("DB_WRITE_TIMEOUT", "10")),
}

_local = threading.local()


def _get_conn():
    """取当前线程的连接，失效则重建。"""
    conn = getattr(_local, "conn", None)
    if conn is not None:
        try:
            conn.ping(reconnect=False)
            return conn
        except pymysql.MySQLError:
            try:
                conn.close()
            except Exception:
                pass
            _local.conn = None
    conn = pymysql.connect(**DB_CONFIG)
    _local.conn = conn
    return conn


def close_conn():
    """关闭当前线程的连接，供测试会话结束时调用。"""
    conn = getattr(_local, "conn", None)
    if conn is not None:
        try:
            conn.close()
        finally:
            _local.conn = None


def query_one(sql, params=None):
    """查一条记录：执行 SQL -> 返回第一条结果。

    params 必须走驱动占位符（%s）绑定，禁止把外部值拼进 sql 字符串。
    """
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()
    except pymysql.MySQLError:
        # 连接可能已被服务端断开，丢弃缓存连接，下次重建
        close_conn()
        raise


def query_one_dict(sql, params=None):
    """查一条记录并返回 {列名: 值} 的 dict，供落库校验按字段名比对。

    与 query_one 的区别：query_one 返回 tuple，只有值没有列名，无法按字段比对。
    """
    conn = _get_conn()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()
    except pymysql.MySQLError:
        close_conn()
        raise


def is_available():
    """检测数据库是否可连，供需要落库校验的用例做快速跳过判断。"""
    try:
        _get_conn()
    except pymysql.MySQLError:
        return False
    return True
