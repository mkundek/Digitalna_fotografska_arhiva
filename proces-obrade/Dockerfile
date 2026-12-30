FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
# -u: ispis se odmah vidi u docker compose logs
CMD ["python", "-u", "worker.py"]
