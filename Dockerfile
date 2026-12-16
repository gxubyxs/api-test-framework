FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

ENV PYTHONPATH=/app
COPY . .
RUN mkdir -p reports logs

CMD ["sh", "-c", "python mock/mock_server.py >/dev/null 2>&1 & sleep 1 && pytest"]
