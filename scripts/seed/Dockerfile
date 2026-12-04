FROM python:3.12-slim
RUN pip install --no-cache-dir httpx==0.27.2
WORKDIR /app
COPY seed.py /app/seed.py
CMD ["python", "/app/seed.py"]
