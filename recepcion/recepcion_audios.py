#----------------------------------------------------------------------------------------------------
#****************************************************************************************************
#--> CLIENTE RECEPTOR Y DISTRIBUIDOR DE AUDIOS (RASPBERRY PI)
#****************************************************************************************************
# Descripcion:
# Este programa actua como cliente del servidor en la nube, consultando periodicamente si existen
# nuevos audios disponibles. 
# Cuando detecta audios nuevos, los descarga, los almacena localmente y envia su informacion a un 
# sistema Kafka para su procesamiento en paralelo.
#
# Para evitar duplicados, se utiliza un timestamp que permite sincronizar la descarga incremental
# de audios, una vez procesado cada audio, se notifica al servidor para su eliminacion.
#
# Funciones principales:
# 1. Consulta de nuevos audios desde el servidor
# 2. Descarga y almacenamiento local de archivos WAV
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
import wave                     #Para el analisis de los archivos .wav que se reciba del servidor
import io                       #Para trabajar con archivo en memoria(para evitar descargar audios vacios)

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
CARPETA = os.getenv("AUDIO_DIR", "/app/almacenamiento/grabaciones")
os.makedirs(CARPETA, exist_ok=True)

#--> Para enviar mensajes a kafka
producer = KafkaProducer(
    bootstrap_servers=os.getenv(
        "KAFKA_BOOTSTRAP_SERVERS",
        "kafka:9092"
    ),
    value_serializer=lambda v: json.dumps(v).encode("utf-8")
)
print("Worker de audio conectado a Kafka")

#--> Para descargar audios no repetidos(nos basamos en el timestamp que enviara el servidor)
ARCHIVO_TS = "/app/estado/ultimo_timestamp_audio.txt"
os.makedirs(os.path.dirname(ARCHIVO_TS), exist_ok=True)

if os.path.exists(ARCHIVO_TS):
    with open(ARCHIVO_TS, "r") as f:
        ultimo_timestamp = float(f.read())
else:
    ultimo_timestamp = 0.0

#**********************************************************************
#--> FUNCION PARA BORRAR EL AUDIO DEL SERVIDOR(PARA EVITAR SATURACION)
#**********************************************************************
def borrado_audio_servidor(audio_id):         
    requests.post(f"{URL}/confirmar/", json={"id": audio_id})

#********************
#--> BUCLE PRINCIPAL
#********************
while True:
    timestamp_no_procesados = []
    ts_audios = []

    try:
        #--> pedir nuevos audios (si hay)
        r = requests.get(f"{URL}/nuevos/", params={"desde": ultimo_timestamp, "tipo": "audio"})
        
        #--> verificamos la conexion con el servidor
        if r.status_code != 200:
            print("Error servidor:", r.status_code)
            time.sleep(1)
            continue

        lista = r.json()

        #--> descargar audios nuevos
        for audio in lista:

            if audio.get("tipo") != "audio":
                continue

            audio_id = audio["id"]
            nombre = audio["archivo"]
            dispositivo = audio["dispositivo"]
            dia_semana = audio["dia_semana"]
            estado_tv = audio["estado_tv"]
            estado_sensores = audio["estado_sensores"]
            tiempo_evento = audio["tiempo_evento"]
            ts = audio["timestamp"]
            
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
                    print("CONEXION CERRADA: Reiniciando worker de audio...")
                    raise SystemExit(1)

                try:
                    conn.rollback()
                except Exception:
                    print("No se pudo recuperar la transaccion de PostgreSQL")
                    raise SystemExit(1)

                timestamp_no_procesados.append(ts)
                continue

            #--> si no existe el dispositivo en la base de datos no descargamos el audio del dispositivo
            if existe is None:
                print(f"Dispositivo {dispositivo} no registrado")
                borrado_audio_servidor(audio_id)
                continue

            #--> si existe el dispositivo en la base de datos actualizamos sus datos
            try:
                cursor.execute(
                    """
                    UPDATE dispositivos_tv_estudio
                    SET
                        estado_tv = %s,
                        estado_sensores = %s
                    WHERE dispositivo_tv = %s
                    """,
                    (
                        estado_tv,
                        estado_sensores,
                        dispositivo
                    )
                )
                conn.commit()

            except Exception as e:
                print("Error actualizando dispositivo:", e)

                if "connection already closed" in str(e).lower():
                    print("CONEXION CERRADA: Reiniciando worker de audio...")
                    raise SystemExit(1)

                try:
                    conn.rollback()
                except Exception:
                    print("No se pudo recuperar la transaccion de PostgreSQL")
                    raise SystemExit(1)

                timestamp_no_procesados.append(ts)
                continue

            #--> descargamos el audio
            archivo = requests.get(f"{URL}/audio/{nombre}")

            #--> evitamos descargar un audio corrupto
            if archivo.status_code != 200:                   
                print("Error descargando audio:", nombre)
                timestamp_no_procesados.append(ts)
                continue

            #--> verificamos que el contenido descargado sea realmente un audio
            tipo_contenido = archivo.headers.get("Content-Type", "")
            if "audio" not in tipo_contenido:
                print("Archivo no es audio:", tipo_contenido)
                borrado_audio_servidor(audio_id)
                continue
            
            #--> verificamos si el WAV contiene muestras por su duracion
            try:
                wav = wave.open(io.BytesIO(archivo.content), "rb")

                frames = wav.getnframes()
                frecuencia = wav.getframerate()
                duracion = frames / frecuencia

                # Aceptar solo audios de 5 seg
                if duracion < 5:
                    print(f"Duracion invalida ({duracion:.2f}s):", nombre)
                    borrado_audio_servidor(audio_id)
                    continue

            except Exception as e:
                print("WAV invalido:", e)
                borrado_audio_servidor(audio_id)
                continue

            #--> guardamos el audio en la carpeta establecida
            ruta_archivo_audio = os.path.join(CARPETA, nombre)

            with open(ruta_archivo_audio, "wb") as f:
                f.write(archivo.content)

            #--> obtenemos los parametros del audio descargado para guardarlos en kafkla 
            mensaje = {
                "ruta": ruta_archivo_audio,
                "id_audio": audio_id,
                "dispositivo": dispositivo,
                "dia_semana": dia_semana,
                "tiempo_evento": tiempo_evento
            }

            try:
                future = producer.send("audio-topic", mensaje)
                result = future.get(timeout=10)
                print("Audio recibido para analisis...")
                print(result)
                borrado_audio_servidor(audio_id)
                ts_audios.append(ts)

            except Exception as e:
                print("Error enviando a Kafka:", e)

                if "connection already closed" in str(e).lower():
                    print("CONEXION CERRADA: Reiniciando worker de audio...")
                    raise SystemExit(1)

                if os.path.exists(ruta_archivo_audio):
                    os.remove(ruta_archivo_audio)
                    print("Audio eliminado")

                timestamp_no_procesados.append(ts)
                continue

        if timestamp_no_procesados:    
            ultimo_timestamp = sorted(timestamp_no_procesados)[0] - 1 #obtenemos un valor menor al menor del timestamp para que este sea tomado en cuenta         
        elif ts_audios:
            ultimo_timestamp = max(ts_audios)

        #--> actualizar ultimo timestamp
        with open(ARCHIVO_TS, "w") as f:
            f.write(str(ultimo_timestamp))

    except Exception as e:
        print("Error:", e)

        if "connection already closed" in str(e).lower():
            print("CONEXION CERRADA: Reiniciando worker de audio...")
            raise SystemExit(1)

    #--> esperar para volver a preguntar
    time.sleep(1) 