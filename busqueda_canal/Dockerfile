FROM python:3.11-slim

WORKDIR /app

# Instalar dependencias
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Instalar Supervisor
RUN apt-get update && \
    apt-get install -y --no-install-recommends supervisor && \
    rm -rf /var/lib/apt/lists/*

# Copiar programa y configuracion
COPY busqueda_canal.py .
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Directorios necesarios
RUN mkdir -p /app/almacenamiento /var/run

# Ejecutar Supervisor
CMD ["supervisord", "-n", "-c", "/etc/supervisor/conf.d/supervisord.conf"]