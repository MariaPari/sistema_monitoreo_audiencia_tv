#-----------------------------------------------------------------------------------------
#*****************************************************************************************
#--> PROCESAMIENTO DE AUDIO PARTE 2 --> GENERACION DE HASH
#*****************************************************************************************
# Descripcion:
# Este programa consume fingerprints desde Kafka, genera hashes compactos para cada uno
# y envia los resultados nuevamente a Kafka para su almacenamiento o comparacion.
#
# Cada fingerprint (f1, f2, dt) es convertido en un hash usando BLAKE2s, reduciendo
# el tamaño de los datos y facilitando busquedas eficientes.
#
# Funciones principales:
# 1. Recepcion de fingerprints desde Kafka
# 2. Generacion de hashes (BLAKE2s)
# 3. Almacenamiento en archivo JSON
# 4. Envio de resultados a Kafka
# 5. Eliminacion de archivos procesados
#-------------------------------------------------------------------------------------------
#*********************
#--> LIBRERIAS USADAS
#*********************
import hashlib
from kafka import KafkaConsumer, KafkaProducer      #Para captar el url del archivo donde se encuentra el fingerprints.json
import json
import os

#**************************************************************************
#--> FUNCION PARA OBTENER LOS HASHES DEL ARCHIVO FINGERPRINT.JSON RECIBIDO
#**************************************************************************
def obtener_hash(ruta_archivo_fingerprints,ruta_archivo_hashs):
    #***************************************
    #--> ABRIR EL ARCHIVO FINGERPRINTS.JSON
    #***************************************
    with open(ruta_archivo_fingerprints, "r") as archivo:
        fingerprints = json.load(archivo)

    #*********************************************
    #--> GENERACION DE HASH PARA CADA FINGERPRINT
    #*********************************************
    hashes = []

    for fp in fingerprints:

        f1, f2, dt = fp

        fingerprint_str = json.dumps([f1, f2, dt], separators=(",", ":"))

        # Generar hash
        hash_obj = hashlib.blake2s(fingerprint_str.encode(), digest_size=8)
        hash_hex = hash_obj.hexdigest()

        # Guardar hash 
        hashes.append([hash_hex])

    #***************************
    #--> GUARDAR HASHES EN JSON
    #***************************
    with open(ruta_archivo_hashs, "w") as archivo:
        json.dump(hashes, archivo, indent=2)

#********************
#--> PARTE PRINCIPAL
#********************
#--> Rutas de almacenamiento
os.makedirs(os.getenv("HASH_DIR"), exist_ok=True)

#--> Para enviar mensajes a kafka --> Ubicacion url donde se encuentra almacenado los hash del audio recibido
producer = KafkaProducer(
    bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"),         #Direccion de Kafka
    value_serializer=lambda v: json.dumps(v).encode('utf-8')
)
print("Contenedor hash conectado a Kafka")

#--> COMUNICACION CON EL KAFKA CONSUMER
consumer = KafkaConsumer(
    "fingerprints-topic",
    bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"),
    auto_offset_reset="latest",
    enable_auto_commit=False,   
    group_id="hashes-audio",
    value_deserializer=lambda x: json.loads(x.decode("utf-8"))
)

print("Esperando fingerprints para generar hashes...")
    
for mensaje in consumer:
    try:
        datos = mensaje.value

        ruta_archivo_fingerprints = datos["ruta"]
        id_audio = datos["id_audio"]
        dispositivo = datos["dispositivo"]
        dia_semana = datos["dia_semana"]
        tiempo_evento = datos["tiempo_evento"]

        #ruta donde se almacenara los hashes del archivo fingerprints.json generado anteriormente
        ruta_archivo_hashs = os.path.join(os.getenv("HASH_DIR"), f"{id_audio}.json")

        #Obtenemos los hashes del archivo fingerprints.json recibido
        obtener_hash(ruta_archivo_fingerprints, ruta_archivo_hashs)

        #Enviar el resultado a kafka
        mensaje_out = {
            "ruta": ruta_archivo_hashs,
            "id_audio": id_audio,
            "dispositivo": dispositivo,
            "dia_semana": dia_semana,
            "tiempo_evento": tiempo_evento
        }

        print("ruta hash guardado:", ruta_archivo_hashs)
        future = producer.send("hashes-topic", mensaje_out)
        future.get(timeout=10)

        # recien confirmar
        consumer.commit()

        print("Hashes enviados correctamente")

        # borramos el archivo fingerprints.json ya procesado
        try:
            if os.path.exists(ruta_archivo_fingerprints):
                os.remove(ruta_archivo_fingerprints)
                print("Archivo fingerprints eliminado")
        except Exception as e:
            print("No se pudo borrar el archivo fingerprints:", e)

    except Exception as e:
        print("Error procesando:", e)
