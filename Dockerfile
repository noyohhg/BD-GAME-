FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends php-cli php-cgi php-sqlite3 php-curl php-mbstring php-gd php-mysql php-zip php-xml php-intl php-bcmath mariadb-server ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY server.py .
COPY static ./static
CMD ["python3","server.py"]
