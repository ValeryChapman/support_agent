FROM postgres:16.2

RUN apt-get update && \
    apt-get install -y \
    build-essential \
    git \
    postgresql-server-dev-16

RUN git clone --branch v0.8.2 https://github.com/pgvector/pgvector.git /tmp/pgvector && \
    cd /tmp/pgvector && \
    make && \
    make install

RUN apt-get install -y postgresql-contrib && \
    rm -rf /var/lib/apt/lists/*

# Установка расширений и создание схемы
COPY docker/postgres/init-extensions.sql /docker-entrypoint-initdb.d/
RUN chmod a+r /docker-entrypoint-initdb.d/*.sql