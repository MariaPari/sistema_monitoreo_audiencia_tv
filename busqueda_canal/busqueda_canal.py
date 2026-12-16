#----------------------------------------------------------------------------------------------------
#****************************************************************************************************
#--> BUSQUEDA DEL CANAL  (MATCHING + REDIS + POSTGRESQL + KAFKA)
#****************************************************************************************************
# Descripcion:
# Este programa consume hashes desde Kafka, realiza la busqueda de coincidencias utilizando Redis
# y calcula el canal de TV mas probable mediante comparacion de fingerprints.
#
# Las coincidencias se almacenan temporalmente en PostgreSQL para calcular probabilidades.
# Si un canal supera el umbral definido, se identifica el programa correspondiente segun horario
# y se envia el resultado al backend mediante WebSocket.
#
# Funciones principales:
# 1. Recepcion de hashes desde Kafka
# 2. Busqueda rapida de coincidencias en Redis
# 3. Identificacion del nombre del canal, programa, tipo de programa, clasificacion
# 4. Envio de resultados al backend (WebSocket)
# 5. Limpieza de datos procesados
#----------------------------------------------------------------------------------------------------

#*********************
#--> LIBRERIAS USADAS
#*********************
import psycopg2
import redis
import json
import time
from websocket import create_connection
from kafka import KafkaConsumer       #Para captar el url del archivo donde se encuentran los hashes.json
from kafka.errors import KafkaError
import json
import os

#******************
#--> CONFIGURACION
#******************
KAFKA_SERVIDOR = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
WS_URL = os.getenv("WS_URL", "ws://backend:8001/ws")

#***********************************
#--> CONEXION CON EL SERVIDOR REDIS 
#***********************************
def conectar_redis():
    while True:
        try:
            r = redis.Redis(
                host=os.getenv("REDIS_HOST"), 
                port=int(os.getenv("REDIS_PORT", "10826")),
                password=os.getenv("REDIS_PASSWORD"),
                decode_responses=True
            )

            r.ping()
            print("Conexion exitosa a Redis", flush=True)
            return r

        except Exception as e:
            print("Error conectando a Redis:", e, flush=True)
            time.sleep(3)

#**************************************************************************
#--> FUNCION PARA LA CONEXION CON LA BASE DE DATOS ALMACENADO EN SUPERBASE
#**************************************************************************
def conectar_postgres():
    while True:
        try:
            conn = psycopg2.connect(
                host=os.getenv("DB_HOST"),
                port=int(os.getenv("DB_PORT", "5432")),
                database=os.getenv("DB_NAME", "postgres"),
                user=os.getenv("DB_USER"),
                password=os.getenv("DB_PASSWORD"),
                sslmode="require"
            )

            cursor = conn.cursor()
            cursor.execute("SELECT 1;")

            print("Conexion exitosa a PostgreSQL", flush=True)
            return conn, cursor

        except Exception as e:
            print("Error conexion PostgreSQL:", e, flush=True)
            time.sleep(3)

#************************************************************
#--> FUNCION PARA ENVIAR DATOS EL AUDIO PROCESADO AL BACKEND 
#************************************************************
def enviar_datos(dispositivo, nombre_canal, programa_tv, inicio, fin):
    try:
        ws = create_connection(WS_URL)
        data = {
            "tipo": "audio",
            "dispositivo": dispositivo,
            "canal": nombre_canal,
            "programa_tv": programa_tv,
            "inicio_programa": inicio.strftime("%H:%M:%S"),
            "fin_programa": fin.strftime("%H:%M:%S")
        }

        ws.send(json.dumps(data))
        ws.close()

        print("Datos enviados correctamente")

    except Exception as e:
        print("error websocket:", e)

#***********************************************************************
#--> FUNCION PARA HALLAR EL PROGRAMA SINTONIZADO DEL CANAL MAS PROBABLE
#***********************************************************************
def buscar_programa_canal(canal, tiempo_evento, dia_semana):

    print("Buscando programa...")
    print("Canal:", canal)
    print("Dia:", dia_semana)
    print("Hora:", tiempo_evento)

    cursor.execute("""
        SELECT nombre_canal, programa_tv, inicio, fin
        FROM programacion_tv
        WHERE
            num_canal = %s
            AND dia_semana = %s
            AND (
                (
                    inicio <= fin
                    AND %s >= inicio
                    AND %s < fin
                )
                OR
                (
                    inicio > fin
                    AND (
                        %s >= inicio
                        OR %s < fin
                    )
                )
            );
    """, (canal, dia_semana, tiempo_evento, tiempo_evento, tiempo_evento, tiempo_evento))

    resultado = cursor.fetchone()

    print("Resultado BD:", resultado)

    if resultado:
        return {
            "nombre_canal": resultado[0],
            "programa_tv": resultado[1],
            "inicio": resultado[2],
            "fin": resultado[3]
        }
    return None

#**********************************************************************
#--> FUNCION PARA REALIZAR LA BUSQUEDA DE LOS CANALES QUE COINCIDENTES
#**********************************************************************
def realizar_busqueda_canalTV(ruta_archivo_hash, audio_id):
    #--> cargamos el hash de la ruta dada
    with open(ruta_archivo_hash, "r") as archivo:
        hash_generados = json.load(archivo)

    hashes = [h[0].lower() for h in hash_generados]              # volvemos a minusculas todos los hashes de la ruta

    #--> realizamos un match en redis (para busqueda mas rapida)
    pipe = r.pipeline()

    for h in hashes:
        pipe.get(h)             # hash → "canal:num_audio"

    resultados = pipe.execute()

    #--> buscamos las coincidencias en memoria (redis)
    coincidencias = {}

    for h, value in zip(hashes, resultados):

        if value is None:
            continue

        canal, num_audio = value.split(":")
        num_audio = int(num_audio)

        key = (canal, num_audio)

        #--> coincidencias encontradas
        if key not in coincidencias:
            coincidencias[key] = {
                "canal_tv": canal,
                "num_audio": num_audio,
                "coincidencia_audio": 0
            }
        coincidencias[key]["coincidencia_audio"] += 1

    #--> CALCULAR LAS PROBABILIDADES DIRECTAMENTE EN RAM
    elementos = list(coincidencias.items())

    # Consultamos todos los totales de Redis mediante un pipeline
    pipe_totales = r.pipeline(transaction=False)

    for (canal, num_audio), val in elementos:
        pipe_totales.get(f"total:{canal}:{num_audio}")

    totales_redis = pipe_totales.execute()
    resultados = []

    for ((canal, num_audio), val), total_audio_redis in zip(elementos, totales_redis):

        if total_audio_redis is None:
            print(f"No existe la clave total:{canal}:{num_audio} en Redis")
            continue

        coincidencia = val["coincidencia_audio"]
        total_audio = int(total_audio_redis)

        if total_audio == 0:
            continue

        probabilidad = (coincidencia / total_audio) * 100
        resultados.append((canal, probabilidad))
    return resultados

#************************************************************
#--> FUNCION PARA REALIZAR EL CALCULO DEL CANAL MAS PROBABLE 
#************************************************************
def busqueda_canal_probable(resultados, dispositivo, tiempo_evento, dia_semana):
    #--> las probabilidades ya fueron calculadas en RAM
    print(resultados)

    #--> umbral para determinar el minimo de probabilidad que debe tener minimamente un canal
    UMBRAL = 1          

    if resultados:
        canal_ganador = max(resultados, key=lambda x: x[1])        #nos quedamos con la maxima probabilidad de los canales

        if canal_ganador[1] >= UMBRAL:
            print("Canal mas probable:", canal_ganador[0])
            print("Probabilidad:", canal_ganador[1], "%")
            res = buscar_programa_canal(int(canal_ganador[0]), tiempo_evento, dia_semana)

            if res:
                enviar_datos(dispositivo, res["nombre_canal"],res["programa_tv"], res["inicio"], res["fin"])
            else:
                print("No hay programa")

        else:
            print("Coincidencia encontrada, pero NO supera el umbral")
    else:
        print("No se encontraron coincidencias")


#*****************************************************
#--> VERIFICAR CONEXIONES CON REDIS, POSTGRES Y KAFKA
#*****************************************************
def verificar_conexiones():

    # Verificar Redis
    try:
        r.ping()
    except redis.exceptions.RedisError as e:
        print("Conexion con Redis perdida:", e, flush=True)
        raise SystemExit(1)

    # Verificar PostgreSQL
    try:
        if conexion_bd.closed != 0:
            raise psycopg2.InterfaceError("Conexion PostgreSQL cerrada")

        cursor.execute("SELECT 1")
        cursor.fetchone()

    except (psycopg2.OperationalError, psycopg2.InterfaceError) as e:
        print("Conexion con PostgreSQL perdida:", e, flush=True)
        raise SystemExit(1)

    # Verificar Kafka
    try:
        consumer.topics()

    except Exception as e:
        print("Conexion con Kafka perdida:", e, flush=True)
        raise SystemExit(1)

#***********************
#--> PROGRAMA PRINCIPAL
#***********************
#--> COMUNICACION CON KAFKA
consumer = KafkaConsumer(
    "hashes-topic",
    bootstrap_servers=KAFKA_SERVIDOR,
    auto_offset_reset="latest",
    enable_auto_commit=False,
    group_id="busqueda-canal",
    value_deserializer=lambda x: json.loads(x.decode("utf-8")),
    max_poll_interval_ms=900000
)

#--> CONEXION CON REDIS
r = conectar_redis()

#--> CONEXION CON POSTGRESQL
conexion_bd, cursor = conectar_postgres()

print("Worker de busqueda iniciado correctamente", flush=True)

#--> CONTROL PARA VERIFICAR CONEXIONES CADA 5 SEGUNDOS
ultimo_chequeo = 0

while True:

    try:

        # Verificar las conexiones cada 5 segundos,
        # incluso cuando no llegan mensajes de Kafka.
        ahora = time.monotonic()

        if ahora - ultimo_chequeo >= 5:
            verificar_conexiones()
            ultimo_chequeo = ahora

        #--> RECIBIR MENSAJES DE KAFKA
        mensajes = consumer.poll(
            timeout_ms=1000,
            max_records=1
        )

        for particion, registros in mensajes.items():

            for mensaje in registros:
                datos = mensaje.value

                audio_id = datos["id_audio"]
                ruta_archivo_hash = datos["ruta"]
                dispositivo = datos["dispositivo"]
                dia_semana = datos["dia_semana"]
                tiempo_evento = datos["tiempo_evento"]

                #--> REALIZAR BUSQUEDA DEL CANAL Y CALCULAR PROBABILIDADES EN RAM
                resultados = realizar_busqueda_canalTV(ruta_archivo_hash, audio_id)

                #--> BUSCAR CANAL MAS PROBABLE
                busqueda_canal_probable(resultados, dispositivo, tiempo_evento, dia_semana)

                #--> FINALIZAR LA TRANSACCION DE LA CONSULTA A POSTGRESQL
                conexion_bd.commit()

                #--> CONFIRMAR MENSAJE EN KAFKA
                consumer.commit()

                #--> ELIMINAR ARCHIVO HASH
                try:
                    if os.path.exists(ruta_archivo_hash):
                        os.remove(ruta_archivo_hash)
                        print("Archivo hash eliminado", flush=True)

                except Exception as e:
                    print("No se pudo borrar el archivo hash:", e, flush=True)

    except Exception as e:

        print("Error procesando:", e, flush=True)

        #--> DETECTAR PERDIDA DE CONEXIONES
        conexion_perdida = isinstance(
            e,
            (
                psycopg2.OperationalError,
                psycopg2.InterfaceError,
                redis.exceptions.RedisError,
                KafkaError
            )
        )

        if conexion_perdida or conexion_bd.closed != 0:

            print(
                "Se perdio una conexion. "
                "Reiniciando worker mediante Supervisor...",
                flush=True
            )

            raise SystemExit(1)

        #--> SI ES OTRO ERROR, INTENTAR RECUPERAR LA TRANSACCION
        try:
            conexion_bd.rollback()

        except Exception as error:
            print("No se pudo recuperar PostgreSQL:", error, flush=True)
            raise SystemExit(1)