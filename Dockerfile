FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home planner && mkdir /data && chown planner /data
COPY main.py schema.sql ./
COPY web ./web
ENV DB_PATH=/data/pocket.db
USER planner
EXPOSE 8000
CMD ["python","-m","uvicorn","main:app","--host","0.0.0.0","--port","8000"]
