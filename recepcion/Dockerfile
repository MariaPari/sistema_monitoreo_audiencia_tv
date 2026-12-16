FROM python:3.11-slim

WORKDIR /app

# Instalar dependencias de Python
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Instalar Supervisor
RUN apt-get update && \
    apt-get install -y supervisor && \
    rm -rf /var/lib/apt/lists/*

# Copiar los dos workers
COPY recepcion_audios.py .
COPY recepcion_imagenes.py .

# Copiar monitor
COPY monitor_kafka.py .

# Configuracion de Supervisor
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Crear directorios
RUN mkdir -p /app/almacenamiento/grabaciones \
    /app/almacenamiento/imagenes \
    /app/estado \
    /var/run

CMD ["supervisord", "-n", "-c", "/etc/supervisor/conf.d/supervisord.conf"]