#----------------------------------------------------------------------------------------------------
#****************************************************************************************************
#--> PROCESAMIENTO DE AUDIO PARTE 1 --> GENERACION DE FRINGERPRINTS
#****************************************************************************************************
# Descripcion:
# Este programa consume audios desde Kafka, genera sus fingerprints mediante analisis de espectrograma
# y envia los resultados nuevamente a Kafka para su posterior comparacion y reconocimiento.
#
# Cada audio es procesado extrayendo picos del espectrograma y combinandolos en pares (f1, f2, dt),
# generando asi una representacion robusta del contenido sonoro.
#
# Funciones principales:
# 1. Recepcion de audios desde Kafka
# 2. Generacion de espectrograma y deteccion de picos
# 3. Creacion de fingerprints (f1, f2, dt)
# 4. Almacenamiento en archivo JSON
# 5. Envio de resultados a Kafka
# 6. Eliminacion del audio procesado
#----------------------------------------------------------------------------------------------------

#*********************
#--> LIBRERIAS USADAS
#*********************
import numpy as np
import librosa
from skimage.feature import peak_local_max
from kafka import KafkaConsumer, KafkaProducer      #Para captar el url del archivo donde se encuentra el audio
import json
import os

#************************************************************
#--> FUNCION PARA OBTENER LOS FINGERPRINTS DEL AUDIO CAPTADO
#************************************************************
def obtener_fingerprint_audio(ruta_audio, ruta_archivo_fingerprints):

    #***************
    #--> PARAMETROS
    #***************
    n_fft = 2048
    hop_length = 512
    ref = np.max
    BIN_SIZE = 4

    #Para la ubicacion de picos locales
    distancia_min = 10        #Distancia minima entre picos
    threshold_db_min = -45    #Filtrado -> solo se detectan picos cuya intensidad sea mayor a -40 dB
    num_picos = 1000           #Para limitar el numero de picos

    #Para la generacion de fingerprints
    cantidad_combinaciones = 5                        #cantidad de combinaciones del pico actual con los siguientes picos

    #************************
    #--> CARGAR AUDIO (.WAV)
    #************************
    senal_audio, frec_muestreo = librosa.load(ruta_audio, sr=None, mono=True)

    #*********************************
    #--> GENERACION DEL ESPECTROGRAMA 
    #*********************************
    espectrograma = abs(librosa.stft(senal_audio, n_fft=n_fft, hop_length=hop_length))
    espectrograma_db = librosa.amplitude_to_db(espectrograma, ref=ref)

    #********************************************************
    #--> DETECCION DE UBICACION DE LOS PICOS LOCALES MAXIMOS
    #********************************************************
    coordenadas_picos = peak_local_max(
        espectrograma_db,
        min_distance=distancia_min,
        threshold_abs=threshold_db_min,
        num_peaks=num_picos
    )

    # Usar directamente los indices del espectrograma
    # t = indice del frame
    # f = indice del bin de frecuencia
    picos = [(t, f) for f, t in coordenadas_picos]

    # Ordenar por tiempo
    picos.sort(key=lambda x: x[0])

    # -------------------------
    # TARGET ZONE
    # -------------------------
    MIN_DT = 2          # minimo de frames
    MAX_DT = 40         # máximo de frames
    MAX_DF = 100        # diferencia máxima de frecuencia
    MAX_COMBINACIONES = 10

    #*************************************************
    #--> GENERACION DE FINGERPRINTS CON TARGET ZONE
    #*************************************************
    fingerprints = []

    for i in range(len(picos)):

        frame1, bin1 = picos[i]
        bin1 = bin1 // BIN_SIZE

        combinaciones = 0

        for j in range(i + 1, len(picos)):

            frame2, bin2 = picos[j]
            bin2 = bin2 // BIN_SIZE

            dt = frame2 - frame1

            if dt > MAX_DT:
                break

            if dt < MIN_DT:
                continue

            df = abs(bin2 - bin1)

            if df <= MAX_DF:

                fingerprints.append([
                    int(bin1),
                    int(bin2),
                    float(dt)
                ])

                combinaciones += 1

                if combinaciones >= MAX_COMBINACIONES:
                    break

    #*****************************************************
    #--> GUARDAR LA LISTA FINGERPRINTS A UN ARCHIVO .JSON 
    #*****************************************************
    with open(ruta_archivo_fingerprints, "w") as archivo:
        json.dump(fingerprints, archivo)


#***********************
#--> PROGRAMA PRINCIPAL
#***********************
#--> Rutas de almacenamiento
os.makedirs(os.getenv("FINGERPRINTS_DIR"), exist_ok=True)

#--> Para enviar mensajes a kafka --> Ubicacion url donde se encuentra almacenado los fingerprints del audio recibido
producer = KafkaProducer(
    bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"),                #Direccion de Kafka
    value_serializer=lambda v: json.dumps(v).encode('utf-8')
)
print("Contenedor fingerprints conectado a Kafka")

#--> COMUNICACION CON EL KAFKA CONSUMER
consumer = KafkaConsumer(
    "audio-topic",
    bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"),
    auto_offset_reset="latest",
    enable_auto_commit=False,   
    group_id="fingerprints-audio",
    value_deserializer=lambda x: json.loads(x.decode("utf-8"))
)
print("Esperando audios para generar fingerprints...")

for mensaje in consumer:
    try:
        datos = mensaje.value

        id_audio = datos["id_audio"]
        ruta_audio = datos["ruta"]
        dispositivo = datos["dispositivo"]
        dia_semana = datos["dia_semana"]
        tiempo_evento = datos["tiempo_evento"]

        ruta_archivo_fingerprints = os.path.join(os.getenv("FINGERPRINTS_DIR"), f"{id_audio}.json")

        #Obtenemos los fingerprints del audio captado
        obtener_fingerprint_audio(ruta_audio, ruta_archivo_fingerprints)

        #Enviar el resultado a kafka
        mensaje_out = {
            "ruta": ruta_archivo_fingerprints,
            "id_audio": id_audio,
            "dispositivo": dispositivo,
            "dia_semana": dia_semana,
            "tiempo_evento": tiempo_evento
        }

        print("ruta fingerprint guardado:", ruta_archivo_fingerprints)
        future = producer.send("fingerprints-topic", mensaje_out)
        future.get(timeout=10)

        # recien confirmar
        consumer.commit()

        print("Fingerprints enviados correctamente")

        # borramos el audio ya procesado
        try:
            if os.path.exists(ruta_audio):
                os.remove(ruta_audio)
                print("Audio eliminado")
        except Exception as e:
            print("No se pudo borrar el audio:", e)

    except Exception as e:
        print("Error procesando:", e)