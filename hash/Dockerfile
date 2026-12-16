FROM python:3.11-slim

WORKDIR /app

# Instalar dependencias
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copiar programa
COPY generar_hash.py .

# Crear carpeta de almacenamiento
RUN mkdir -p /app/almacenamiento/hashes

# Ejecutar programa
CMD ["python", "-u", "generar_hash.py"]