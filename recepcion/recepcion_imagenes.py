#----------------------------------------------------------------------------------------------------
#****************************************************************************************************
#--> CLIENTE RECEPTOR Y DISTRIBUIDOR DE IMAGENES (RAZPBERRY PI)
#****************************************************************************************************
# Descripcion:
# Este programa actua como cliente del servidor en la nube, consultando periodicamente si existen
# nuevas imagenes disponibles. 
# Cuando detecta imagenes nuevas, los descarga, los almacena localmente y envia su informacion a un 
# sistema Kafka para su procesamiento en paralelo.
#
# Para evitar duplicados, se utiliza un timestamp que permite sincronizar la descarga incremental
# de imagenes, una vez procesado cada audio, se notifica al servidor para su eliminacion.
#
# Funciones principales:
# 1. Consulta de nuevas imagenes desde el servidor
# 2. Descarga y almacenamiento local de archivos JPG
# 3. Envio de metadata a Kafka para procesamiento distribuido
# 4. Confirmacion de recepcion y eliminacion en el servidor
#----------------------------------------------------------------------------------------------------

#*********************
#--> LIBRERIAS USADAS
#*********************
import requests
import time
import os
from kafka import KafkaProducer #Para permitir la atencion de solicitudes de forma paralela
import json
import psycopg2                 #Para acceder a la base de datos en supabase
from PIL import Image           #Para el analisis de las imagenes recibidas del servidor
import io                       #Para trabajar con archivo en memoria(para evitar descargar imagenes corruptas)

#*****************************************
#--> CONEXION A LA BASE DE DATOS SUPABASE
#*****************************************
conn = psycopg2.connect(
    host=os.getenv("DB_HOST"),
    port=os.getenv("DB_PORT", "5432"),
    database=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    sslmode="require"
)
cursor = conn.cursor()

#********************************
#--> URL DEL SERVIDOR EN LA NUBE
#********************************
URL = os.getenv("RENDER_URL")
CARPETA = os.getenv("IMAGE_DIR", "/app/almacenamiento/imagenes")
os.makedirs(CARPETA, exist_ok=True)

#--> Para enviar mensajes a kafka
producer = KafkaProducer(
    bootstrap_servers=os.getenv(
        "KAFKA_BOOTSTRAP_SERVERS",
        "kafka:9092"
    ),
    value_serializer=lambda v: json.dumps(v).encode("utf-8")
)
print("Worker de imagenes conectado a Kafka")

#--> Para descargar imagenes no repetidos(nos basamos en el timestamp que enviara el servidor)
ARCHIVO_TS = "/app/estado/ultimo_timestamp_imagen.txt"
os.makedirs(os.path.dirname(ARCHIVO_TS), exist_ok=True)

if os.path.exists(ARCHIVO_TS):
    with open(ARCHIVO_TS, "r") as f:
        ultimo_timestamp = float(f.read())
else:
    ultimo_timestamp = 0.0

#**********************************************************************
#--> FUNCION PARA BORRAR LA IMAGEN DEL SERVIDOR(PARA EVITAR SATURACION)
#**********************************************************************
def borrado_imagen_servidor(imagen_id):       
    requests.post(f"{URL}/confirmar/",json={"id": imagen_id})  

#********************
#--> BUCLE PRINCIPAL
#********************
while True:
    timestamp_no_procesados = []
    ts_imagenes = []

    try:
        #--> pedir nuevas imagenes (si hay)
        r = requests.get(f"{URL}/nuevos/", params={"desde": ultimo_timestamp, "tipo": "imagen"})
        
        #--> verificamos la conexion con el servidor
        if r.status_code != 200:
            print("Error servidor:", r.status_code)
            time.sleep(1)
            continue

        lista = r.json()

        #--> descargar imagenes nuevas
        for imagen in lista:

            if imagen.get("tipo") != "imagen":
                continue

            imagen_id = imagen["id"]
            nombre = imagen["archivo"]
            dispositivo = imagen["dispositivo"]
            ts = imagen["timestamp"]

            #--> verificamos si el dispositivo recibido se encuentra registrado en la base de datos
            try:
                cursor.execute(
                    """
                    SELECT 1
                    FROM dispositivos_tv_estudio
                    WHERE dispositivo_tv = %s
                    """,
                    (dispositivo,)
                )
                existe = cursor.fetchone()

            except Exception as e:
                print("Error consultando dispositivo:", e)

                if "connection already closed" in str(e).lower():
                    print("CONEXION CERRADA: Reiniciando worker de imagenes...")
                    raise SystemExit(1)

                try:
                    conn.rollback()
                except Exception:
                    print("No se pudo recuperar la transaccion de PostgreSQL")
                    raise SystemExit(1)

                timestamp_no_procesados.append(ts)
                continue

            #--> si no existe el dispositivo en la base de datos no descargamos la imagen del dispositivo
            if existe is None:
                print(f"Dispositivo {dispositivo} no registrado")
                borrado_imagen_servidor(imagen_id)
                continue
            
            #--> descargamos la imagen del servidor
            #print("Descargando:", nombre)
            archivo = requests.get(f"{URL}/imagen/{nombre}")

            #--> evitamos descargar una imagen corrupta
            if archivo.status_code != 200:                   
                print("Error descargando imagen:", nombre)
                timestamp_no_procesados.append(ts)
                continue

            #--> verificamos que el contenido descargado sea realmente una imagen
            tipo_contenido = archivo.headers.get("Content-Type", "")
            if "image" not in tipo_contenido:
                print("Archivo no es una imagen:", tipo_contenido)
                borrado_imagen_servidor(imagen_id)                     # si no es una imagen lo borramos del servidor
                continue
            
            #--> verificamos si la imagen esta corrupta o no
            try:
                img = Image.open(io.BytesIO(archivo.content))
                if img.width <= 10 and img.height <= 1:
                    print("Imagen de error:", nombre)
                    borrado_imagen_servidor(imagen_id)
                    continue

            except Exception as e:
                print("Imagen invalida:", e)
                borrado_imagen_servidor(imagen_id)
                continue

            #--> guardamos la imagen en la ruta establecida
            ruta_archivo_imagen = os.path.join(CARPETA, nombre)

            with open(ruta_archivo_imagen, "wb") as f:
                f.write(archivo.content)

            #--> obtenemos los parametros de la imagen descargada para guardarlos en kafkla 
            mensaje = {
                "ruta": ruta_archivo_imagen,
                "dispositivo": dispositivo
            }

            try:
                future = producer.send("imagen-topic", mensaje)
                result = future.get(timeout=10)
                print("Imagen recibida para procesamiento...")
                print(result)
                #print("Enviado a Kafka:", result)
                borrado_imagen_servidor(imagen_id)
                ts_imagenes.append(ts)

            except Exception as e:
                print("Error enviando a Kafka:", e)

                if "connection already closed" in str(e).lower():
                    print("CONEXION CERRADA: Reiniciando worker de imagenes...")
                    raise SystemExit(1)

                if os.path.exists(ruta_archivo_imagen):
                    os.remove(ruta_archivo_imagen)
                    print("Imagen eliminada")

                timestamp_no_procesados.append(ts)
                continue

        if timestamp_no_procesados:             
            ultimo_timestamp = sorted(timestamp_no_procesados)[0] - 1 #obtenemos un valor menor al menor del timestamp para que este sea tomado en cuenta
        elif ts_imagenes:
            ultimo_timestamp = max(ts_imagenes)

        # actualizar ultimo timestamp
        with open(ARCHIVO_TS, "w") as f:
            f.write(str(ultimo_timestamp))

    except Exception as e:
        print("Error:", e)

        if "connection already closed" in str(e).lower():
            print("CONEXION CERRADA: Reiniciando worker de imagenes...")
            raise SystemExit(1)

    #--> esperar para volver a preguntar
    time.sleep(3) 