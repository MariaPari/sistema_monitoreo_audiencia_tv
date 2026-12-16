FROM python:3.11-slim

WORKDIR /app

# Dependencias del sistema
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    build-essential \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Instalar PyTorch y Torchvision para CPU
RUN pip install --no-cache-dir \
    torch==2.5.1+cpu \
    torchvision==0.20.1+cpu \
    --index-url https://download.pytorch.org/whl/cpu

# Instalar las demas dependencias
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copiar el programa
COPY deteccion_ia.py .

# Copiar los pesos de ResNet34
COPY modelos/ /app/modelos/

# Crear directorios
RUN mkdir -p /app/model_cache/insightface \
    /app/model_cache/huggingface

# Ejecutar el programa
CMD ["python", "-u", "deteccion_ia.py"]