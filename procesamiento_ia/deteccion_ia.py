#-----------------------------------------------------------------------------------------
#*****************************************************************************************
#--> PROCESAMIENTO DE IMAGENES CON INTELIGENCIA ARTIFICIAL
#*****************************************************************************************
# Descripcion:
# Este programa funciona como un consumidor de Kafka encargado de procesar
# imagenes enviadas desde dispositivos ESP32-CAM.

# El sistema no utiliza un servidor HTTP tradicional, sino que opera como un proceso
# continuo que permanece escuchando mensajes en tiempo real desde un topic
# de Kafka llamado "imagen-topic".

# Funcionamiento general:
# 1. El programa consume mensajes desde Kafka que contienen la ruta de la imagen, asi como 
#    el nombre del dispositivo y tiempo del evento en el que se tomo la foto, las cuales 
#    fueron almacenadas previamente en la recepcion de imagenes.
#
# 2. Cada imagen es cargada desde disco y procesada mediante modelos de inteligencia
#    artificial previamente inicializados:
#       - Detección de rostros (InsightFace - SCRFD)
#       - Clasificación de emociones (ViT Face Expression)
#       - Estimación de edad y género (ResNet34)
#
# 3. Los modelos se cargan una sola vez al iniciar el programa, optimizando el uso
#    de memoria y reduciendo latencia en el procesamiento.
#
# 4. El programa procesa cada mensaje de forma secuencial, generando resultados en
#    formato JSON que incluyen:
#       - tipo de contenido analisado (imagen) 
#       - Cantidad de personas detectadas
#       - Tiempo en el que sucedio la captura de la foto
#       - Genero estimado
#       - Rango de edad
#       - Emocion predominante
#
# 5. Una vez procesada la imagen, el mensaje es confirmado (commit en Kafka) y la
#    imagen es eliminada del almacenamiento local para liberar espacio.
#-----------------------------------------------------------------------------------------

#**************
#--> LIBRERIAS
#**************
import cv2
from insightface.app import FaceAnalysis
import torch
import torchvision.transforms as transforms
import torch.nn as nn
from torchvision import models
from PIL import Image
from transformers import pipeline
from kafka import KafkaConsumer
import json
import os
from websocket import create_connection

#******************
#--> CONFIGURACION
#******************
KAFKA_SERVIDOR = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
WS_URL = os.getenv("WS_URL", "ws://backend:8001/ws")

RUTA_MODELO = "/app/modelos/res34_fair_align_multi_7_20190809.pt"
RUTA_CACHE = "/app/model_cache"

#****************************************
# MODELO PARA DETECTAR ROSTROS --> SCRFD
#****************************************
detector_rostros = FaceAnalysis(
    name="buffalo_l",
    allowed_modules=["detection"],
    providers=["CPUExecutionProvider"],
    root=f"{RUTA_CACHE}/insightface"
)

detector_rostros.prepare(
    ctx_id=0,
    det_size=(320, 320)
)

#*********************************************
# MODELO DE EMOCIONES --> ViT Face Expression
#*********************************************
emotion_pipe = pipeline(
    "image-classification",
    model="trpakov/vit-face-expression",
    device=-1,
    model_kwargs={
        "cache_dir": f"{RUTA_CACHE}/huggingface"
    }
)

emociones_es = {
    "happy": "feliz",
    "sad": "triste",
    "neutral": "neutral",
    "angry": "enojado",
    "fear": "miedo",
    "surprise": "sorpresa",
    "disgust": "asco"
}

#**************************************
# MODELO DE EDAD Y GENERO --> ResNet34
#**************************************
model = models.resnet34(weights=None)
model.fc = nn.Linear(model.fc.in_features, 18)
model.load_state_dict(torch.load(RUTA_MODELO, map_location=torch.device("cpu"), weights_only=True))
model.eval()

#--> CLASES
clase_genero = ['Masculino', 'Femenino']

clase_edad = [
    '0-2',
    '3-9',
    '10-19',
    '20-29',
    '30-39',
    '40-49',
    '50-59',
    '60-69',
    '70+'
]

#--> TRANSFORMACIONES
transform = transforms.Compose([
    transforms.Resize((224,224)),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225]
    )
])

#************************************************************
#--> FUNCION PARA CLASIFICAR SEGUN EL RANGO DE EDAD OBTENIDO
#************************************************************
def clasificar_edad(edad):
    if edad in ['0-2', '3-9']:
        return "infantil"
    elif edad == '10-19':
        return "adolescente"
    elif edad == '20-29':
        return "adulto_joven"
    elif edad in ['30-39', '40-49', '50-59']:
        return "adulto"
    else:
        return "adulto_mayor"
    
#**********************************
#--> FUNCION PARA DETECTAR ROSTROS 
#**********************************
def detectar_rostros(imagen):

    rostros = detector_rostros.get(imagen)

    #--> LISTA DE ROSTROS
    rostros_recortados = []

    # Tamano uniforme
    TAMANO = (224, 224)

    #--> RECORRER ROSTROS
    for rostro in rostros:       # detectamos si hay rostros o no dentro de la imagen

            # Obtener coordenadas
            x1, y1, x2, y2 = map(int, rostro.bbox)
            if x1 < 0 or y1 < 0 or x2 > imagen.shape[1] or y2 > imagen.shape[0]:
                continue

            # Recortar rostro
            rostro = imagen[y1:y2, x1:x2]

            # Evitar errores
            if rostro.size == 0:
                continue

            # Redimensionar
            rostro = cv2.resize(rostro, TAMANO)

            # Guardar rostro
            rostros_recortados.append({
                "rostro": rostro,
                "coords": (x1, y1, x2, y2)
            })
    cantidad = len(rostros_recortados)

    return rostros_recortados,cantidad
    
#*****************************************************
#--> FUNCION PARA DETECTAR LA EMOCION DE CADA PERSONA
#*****************************************************
def detectar_emocion(rostro_bgr):
    try:
        rostro_rgb = cv2.cvtColor(rostro_bgr,cv2.COLOR_BGR2RGB)
        rostro_pil = Image.fromarray(rostro_rgb)

        result = emotion_pipe(rostro_pil)

        emocion = max(result,key=lambda x: x["score"])["label"]

        return emocion

    except:
        return "neutral"

#********************************************************************
#--> FUNCION PARA DETECTAR LA EDAD Y GENERO DE CADA ROSTRO DETECTADO
#********************************************************************
def detectar_edad_genero(rostros_recortados):
    resultados = []
    for dato in rostros_recortados:
        rostro = dato["rostro"]
        emocion_en = detectar_emocion(rostro)
        emocion = emociones_es.get(emocion_en, emocion_en)

        # BGR -> RGB
        frame_rgb = cv2.cvtColor(rostro, cv2.COLOR_BGR2RGB)

        # PIL
        img = Image.fromarray(frame_rgb)

        # Transformar
        img = transform(img)
        img = img.unsqueeze(0)

        # PREDICCION --> EDAD Y GENERO
        with torch.no_grad():

            outputs = model(img)

            # GENERO
            salida_genero = outputs[:, 7:9]
            genero_predecido = torch.argmax(salida_genero, dim=1)
            genero = clase_genero[genero_predecido.item()]

            # EDAD
            salida_edad = outputs[:, 9:18]
            edad_predecida = torch.argmax(salida_edad, dim=1)
            rango_edad = clase_edad[edad_predecida.item()]
            edad = clasificar_edad(rango_edad)

        resultados.append({
            "genero": genero,
            "edad": edad,
            "emocion": emocion
        })
    return resultados

#************************************************************
#--> FUNCION PARA ENVIAR DATOS EL AUDIO PROCESADO AL BACKEND 
#************************************************************
def enviar_datos(dispositivo, cantidad, resultados):
    ws = None
    try:
        ws = create_connection(WS_URL, timeout=30)

        data = {
            "tipo": "imagen",
            "dispositivo": dispositivo,
            "cantidad": cantidad,
            "resultados": resultados
        }

        ws.send(json.dumps(data))
        print("Datos enviados correctamente", flush=True)

    except Exception as e:
        print("Error websocket:", e, flush=True)
        raise

    finally:
        if ws is not None:
            ws.close()

#************************
#--> PROGRAMA PRINCIPAL 
#************************
#--> COMUNICACION CON EL KAFKA CONSUMER
consumer = KafkaConsumer(
    "imagen-topic",
    bootstrap_servers=KAFKA_SERVIDOR,
    auto_offset_reset="latest",
    enable_auto_commit=False,   
    group_id="analisis-ia",
    value_deserializer=lambda x: json.loads(x.decode("utf-8"))
)

print("IA escuchando Kafka...")

#--> Recorremos los mensajes recibidos mediante kafka
for mensaje in consumer:
    try:
        datos = mensaje.value

        ruta_archivo_imagen = datos["ruta"]
        dispositivo = datos["dispositivo"]

        #--> leer imagen
        img = cv2.imread(ruta_archivo_imagen)

        if img is None:
            print("Imagen no encontrada. Se descarta el mensaje.", flush=True)
            consumer.commit()
            continue

        #--> redimensionamos
        MAX_SIZE = 1280
        h, w = img.shape[:2]

        if max(h, w) > MAX_SIZE:
            scale = MAX_SIZE / max(h, w)
            img = cv2.resize(img, (int(w * scale), int(h * scale)))

        #--> funcion para detectar rostros en la imagen
        rostros_recortados, cantidad = detectar_rostros(img)
 
        #--> funcion para obtener los resultados: emocion, edad, genero 
        resultados = detectar_edad_genero(rostros_recortados)

        print({
            "dispositivo": dispositivo,
            "cantidad": cantidad,
            "resultados": resultados
        })
        #--> enviamos los resultados obtenidos al backend
        enviar_datos(dispositivo, cantidad, resultados)

        # recien confirmar
        consumer.commit()

        # borramos la imagen ya procesada
        try:
            if os.path.exists(ruta_archivo_imagen):
                os.remove(ruta_archivo_imagen)
                print("Imagen eliminada")
        except Exception as e:
            print("No se pudo borrar la imagen:", e)

    except Exception as e:
        print("Error procesando:", e)