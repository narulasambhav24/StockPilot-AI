FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY frontend frontend
COPY mcp-server mcp-server
COPY sample-data sample-data
COPY init.py .
ENV DB_PATH=/data/store.db
RUN mkdir /data
CMD ["sh","-ec","test -n \"$ADMIN_PASSWORD\" && test -n \"$ANALYST_PASSWORD\" && test -n \"$MANAGER_PASSWORD\" && test -n \"$READER_KEY\" && test -n \"$OPERATOR_KEY\" || exit 1; test -f /data/store.db || python init.py; exec python -m uvicorn backend.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
