FROM python:3.12-slim
WORKDIR /app
COPY server.py .
COPY static ./static
CMD ["python3","server.py"]
