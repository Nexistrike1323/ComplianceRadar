FROM python:3.12-slim

WORKDIR /app
COPY worker/requirements.txt ./worker_requirements.txt
RUN pip install --no-cache-dir -r worker_requirements.txt

COPY backend/app ./backend/app
COPY worker ./worker

CMD ["python", "worker/worker.py"]
