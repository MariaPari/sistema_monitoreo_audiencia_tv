
FROM python:3.11-slim

WORKDIR /app

# Instalar dependencias del sistema para procesar audio
RUN apt-get update && \
    apt-get install -y --no-install-recommends libsndfile1 && \
    rm -rf /var/lib/apt/lists/*

# Instalar dependencias Python
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copiar programa
COPY generar_fingerprints.py .

# Crear carpeta de almacenamiento
RUN mkdir -p /app/almacenamiento/fingerprints

CMD ["python", "-u", "generar_fingerprints.py"]