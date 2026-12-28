FROM python:3.12-slim

WORKDIR /app

COPY m03/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY common/ ./common/
COPY m03/ .

CMD ["python", "-u", "m03.py"]