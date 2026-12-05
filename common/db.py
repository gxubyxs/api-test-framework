# -*- coding: utf-8 -*-
"""数据库连接：默认从环境变量读取，不要把真实密码写进代码。"""
import os

import pymysql

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "127.0.0.1"),
    "user": os.environ.get("DB_USER", "test_user"),
    "password": os.environ.get("DB_PASSWORD", "change_me"),
    "database": os.environ.get("DB_NAME", "test_db"),
    "autocommit": True,
    "connect_timeout": 3,
}


def query_one(sql):
    """查一条记录：连库 -> 执行 SQL -> 返回第一条结果"""
    conn = pymysql.connect(**DB_CONFIG)
    try:
        cursor = conn.cursor()
        cursor.execute(sql)
        return cursor.fetchone()
    finally:
        conn.close()


def is_available():
    """检测数据库是否可连，供需要落库校验的用例做快速跳过判断。"""
    try:
        conn = pymysql.connect(**DB_CONFIG)
    except pymysql.MySQLError:
        return False
    conn.close()
    return True
