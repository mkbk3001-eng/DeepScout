FROM python:3.12-slim
ENV BIND_HOST=0.0.0.0 DATA_DIR=/data PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home worker && mkdir /data && chown worker /data
COPY . .
USER worker
EXPOSE 8312
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8312/health',timeout=3)"
CMD ["python","app.py"]
