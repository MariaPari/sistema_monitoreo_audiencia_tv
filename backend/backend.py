#-------------------------------------------------------------------------------------------
#*******************************************************************************************
# SISTEMA DE MONITOREO Y ANALISIS DE AUDIENCIA TELEVISIVA EN TIEMPO REAL
#*******************************************************************************************
# Este sistema recibe datos de audio e imagen enviados por dispositivos IoT instalados
# en hogares, con el objetivo de analizar el comportamiento de audiencia televisiva.
#
# El backend desarrollado con FastAPI y WebSockets permite:
# - Recibir datos en tiempo real desde multiples dispositivos.
# - Detectar el canal y programa de TV observado.
# - Calcular metricas de audiencia como:
#       * Rating
#       * Share
#       * Pico de audiencia
#       * Crecimiento de audiencia
#       * Promedio ponderado de audiencia
# - Analizar caracteristicas demograficas de la audiencia:
#       * Genero
#       * Emociones
#       * Tipo de audiencia por edad
# - Obtener estadisticas de programas de TV en emision.
# - Almacenar automaticamente las metricas en Supabase/PostgreSQL para que el frontend acceda 
#   a ellas en tiempo real.
# - Limpiar y reiniciar metricas diariamente manteniendo un historial historico.
#
# El sistema utiliza procesamiento asincrono con asyncio para permitir:
# - Recepcion concurrente de datos.
# - Calculo de metricas en tiempo real.
# - Persistencia eficiente en base de datos.
# - Ejecucion paralela de tareas.
#-----------------------------------------------------------------------------------------------
            # AUDIO (SISTEMA 1)
            # {
            #    "tipo": "audio",
            #    "dispositivo": dispositivo,
            #    "canal": nombre_canal,
            #    "programa_tv": programa_tv,           
            #    "inicio_programa": inicio       # 
            #    "fin_programa": fin             #
            #}

            # VISION (SISTEMA 2)
            # Datos esperados de la vision:
            #{
            #"tipo": "imagen",
            #"dispositivo": dispositivo,
            #"cantidad": cantidad,
            #"resultados": [{'genero': 'femenino','edad': 'adolescente', 'emocion': 'feliz'}, {}
            #]}

#**************
#--> LIBRERIAS
#**************
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import asyncio                                #para tareas en paralelo
from collections import Counter               #para el conteo de genero, emociones y edades
import asyncpg
from datetime import datetime                 #para obtener la hora actual cuando ocurre el evento (pico maximo de audiencia por canal)
from datosSupabase import guardar_metricas_bd, limpiar_tablas_bd, guardar_historial_diario
import calcularMetricas as mp
import os

app = FastAPI()

# Conexion base de datos --> supabase
db = None

clientes = set()
usuarios = {}
historial_audiencia = []

#--> memoria temporal para los datos que lleguen de audio e imagen
estado_dispositivos = {}

#--> variables para obtener el rating de cada canal de tv
canales_activos = {}         # canal -> dispositivos activos {"UNITEL": {"TV001",..},...}
dispositivo_canal = {}       # dispositivo -> canal actual
TOTAL_TVS_ESTUDIO = 0        # total TVs registradas en estudio

#--> variables para obtener numero de personas por canal, genero, emocion y tipo de audiencia
personas_canal = {}          # canal -> {dispositivo: cantidad_personas,...}
audiencia_detallada = {}
historial_audiencia_canal = {}

#--> variable flag para realizar calculos solo cuando  hayga un nuevo dato de parte del websocket
CAMBIO = 0              

#--> para que se haga el calculo de las metricas para cada dispositivo que llegue en orden (para evitar calculos incorrectos)
lock = asyncio.Lock()

buffer_eventos = {}        #para guardar temporalmente los datos de tipo "audio" e "imagen" para una correcta sincronizacion
pico_audiencia = {}        #para el almacenamiento de pico de audiencia por canal de tv
estadisticas_programa = {} #para obtener la audiencia promedio, el genero dominante, emocion dominante y tipo de audiencia dominante del programa de tv observado
fecha_actual = datetime.now().date() #para el reinicio del sistema cada 24 horas

#--> lista de canales de television del sistema
CANALES_TV = [
    "unitel",
    "redUno",
    "bolivision",
    "atb",
    "tvu"
]

#****************************************************************************
#--> FUNCION PARA CARGAR EL TOTAL TVS ESTUDIO DE LA BASE DE DATOS (SUPABASE)
#****************************************************************************
async def cargar_total_tvs():
    global TOTAL_TVS_ESTUDIO
    async with db.acquire() as conn:
        TOTAL_TVS_ESTUDIO = await conn.fetchval(   #me devuelve un solo valor
            "SELECT COUNT(*) FROM dispositivos_tv_estudio"
        )
    print("TOTAL TVS ESTUDIO:", TOTAL_TVS_ESTUDIO)

#*************************************************
#--> FUNCION PARA ACTUALIZAR CANAL DE DISPOSITIVO
#*************************************************
def actualizar_dispositivo(dispositivo, canal):
    #--> si el dispositivo ya estaba en otro canal 
    if dispositivo in dispositivo_canal:
        canal_anterior = dispositivo_canal[dispositivo]

        if canal_anterior != canal:                                      # si cambio de canal
            if canal_anterior in canales_activos:
                canales_activos[canal_anterior].discard(dispositivo)
 
            if canal_anterior in personas_canal:                         # eliminar personas del canal anterior
                if dispositivo in personas_canal[canal_anterior]:
                    del personas_canal[canal_anterior][dispositivo]

    #--> si el canal no existe --> crear
    if canal not in canales_activos:
        canales_activos[canal] = set()

    #--> agregamos el dispositivo al canal
    canales_activos[canal].add(dispositivo)

    #--> guardamos canal actual
    dispositivo_canal[dispositivo] = canal

#***********************************************
#--> FUNCION PARA ACTUALIZAR PERSONAS POR CANAL
#***********************************************
def actualizar_personas_canal(dispositivo, canal, cantidad_personas):
    #--> si el canal no existe creamos un diccionario con ese nombre
    if canal not in personas_canal:
        personas_canal[canal] = {}

    #--> eliminamos dispositivo de otros canales
    for ch in list(personas_canal.keys()):
        if dispositivo in personas_canal[ch]:
            if ch != canal:                                               # si estaba en otro canal
                del personas_canal[ch][dispositivo]

    #--> actualizamos la cantidad de personas
    personas_canal[canal][dispositivo] = cantidad_personas

#***************************************************************************************
#--> FUNCION PARA ACTUALIZAR LA AUDIENCIA (CANTIDAD, GENERO, EMOCION Y TIPO DE PERSONA)
#***************************************************************************************
def actualizar_audiencia_detallada(dispositivo, canal, resultados):
    # crear canal si no existe
    if canal not in audiencia_detallada:
        audiencia_detallada[canal] = {}

    # eliminar dispositivo de otros canales
    for ch in list(audiencia_detallada.keys()):
        if dispositivo in audiencia_detallada[ch]:
            if ch != canal:
                del audiencia_detallada[ch][dispositivo]

    # guardar resultados actuales
    audiencia_detallada[canal][dispositivo] = resultados

#***************************************************************************************************
#--> FUNCION PARA CALCULAR EL PROMEDIO PONDERADO DE AUDIENCIA, GENERO, EMOCION, TIPO DE AUDIENCIA
#    DEL PROGRAMA DE TV EN TRANSMISION
#***************************************************************************************************
def actualizar_estadisticas_programa(canal, programa, inicio_programa, fin_programa, audiencia, resultados):
    ahora = datetime.now().time()
    # verificar si estamos dentro del rango del programa
    if not (inicio_programa <= ahora <= fin_programa):
        return

    # crear canal
    if canal not in estadisticas_programa:
        estadisticas_programa[canal] = {}

    # crear programa
    if programa not in estadisticas_programa[canal]:
        estadisticas_programa[canal][programa] = {
            "suma_ponderada": 0,
            "suma_pesos": 0,
            "peso_actual": 0,
            "promedio_programa": 0,
            "genero": Counter(),
            "emocion": Counter(),
            "tipo_audiencia": Counter()
        }

    datos = estadisticas_programa[canal][programa]

    #--> Acumulamos la cantidades para cada genero, emocion y tipo de persona en ese rango de horario
    for persona in resultados:                                  # recorrer personas detectadas
        genero = persona.get("genero", "desconocido")
        emocion = persona.get("emocion", "desconocido")
        edad = persona.get("edad", "desconocido")

        datos["genero"][genero] += 1
        datos["emocion"][emocion] += 1
        datos["tipo_audiencia"][edad] += 1

    #--> Calculamos la audiencia promedio ponderado en ese rango de horario
    datos["peso_actual"] += 1
    peso = datos["peso_actual"]
    datos["suma_pesos"] += peso
    datos["suma_ponderada"] += audiencia * peso
    datos["promedio_programa"] = round(datos["suma_ponderada"] / datos["suma_pesos"],2)  

#*******************************************************
#--> FUNCION PARA OBTENER EL PROGRAMA MAS VISTO DEL DIA
#*******************************************************
def obtener_programa_mas_visto():
    mejor_programa = None
    mejor_canal = None
    mejor_promedio = -1
    datos_finales = None
    metricas_programa = mp.obtener_programas_dominantes(estadisticas_programa)

    for canal, programas in metricas_programa.items():
        for programa, datos in programas.items():
            promedio = datos["promedio_ponderado"]
            if promedio > mejor_promedio:
                mejor_promedio = promedio
                mejor_programa = programa
                mejor_canal = canal
                datos_finales = datos
    return {
        "programa": mejor_programa,
        "canal": mejor_canal,
        "promedio": mejor_promedio,
        "datos": datos_finales
    }

#****************************************
#--> FUNCION PARA EL CALCULO DE METRICAS
#****************************************
def calcular_metricas():

    rating_por_canal = mp.calcular_rating(canales_activos, TOTAL_TVS_ESTUDIO, CANALES_TV)
    share_por_canal, espectadores_por_canal, espectadores_totales_activos = mp.calcular_share(personas_canal, CANALES_TV)
    tasa_crecimiento_audiencia, total_tvs_activas  = mp.calcular_tasa_crecimiento_y_tvs_activos(historial_audiencia, canales_activos)
    audiencia_canales = mp.calcular_audiencia_detallada(espectadores_por_canal, audiencia_detallada, CANALES_TV)

    mp.actualizar_pico_audiencia(espectadores_por_canal, pico_audiencia)
    mp.actualizar_historial_canal(espectadores_por_canal, historial_audiencia_canal)
    crecimiento_por_canal = mp.calcular_crecimiento_por_canal(historial_audiencia_canal)
    promedio_ponderado_por_canal = mp.calcular_promedio_ponderado_por_canal(historial_audiencia_canal)
    metricas_programa_emitido = mp.obtener_programas_dominantes(estadisticas_programa)

    #--> RETORNO FINAL
    return {
        #--> PARA EL DASBOARD PRINCIPAL <--
        "rating": rating_por_canal,
        "share": share_por_canal,
        "audiencia_actual": espectadores_totales_activos,
        "tasa_crecimiento": round(tasa_crecimiento_audiencia, 2),
        "tvs_activas": total_tvs_activas,
        "total_tvs_estudio": TOTAL_TVS_ESTUDIO,

        #--> PARA EL DASBOARD DE CADA CANAL DE TV <--
        "audiencia_detallada": audiencia_canales,
        "pico_audiencia_por_canal": pico_audiencia,
        "crecimiento_por_canal": crecimiento_por_canal,
        "promedio_ponderado_por_canal": promedio_ponderado_por_canal,
        "metricas_programa": metricas_programa_emitido
    }

#******************************************
#--> FUNCION PARA LIMPIAR METRICAS DEL DIA
#******************************************
def limpiar_metricas():
    historial_audiencia.clear()
    canales_activos.clear()
    dispositivo_canal.clear()
    personas_canal.clear()
    audiencia_detallada.clear()
    historial_audiencia_canal.clear()
    pico_audiencia.clear()
    estadisticas_programa.clear()
    buffer_eventos.clear()

#****************************************
#--> FUNCION PARA EL WEBSOCKET PRINCIPAL
#****************************************
@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    clientes.add(websocket)

    global CAMBIO
    try:
        while True:

            data = await websocket.receive_json()
            dispositivo = data["dispositivo"]
            tipo = data["tipo"]

            # crear estructura si no existe
            estado_dispositivos.setdefault(dispositivo, {"audio": {}, "imagen": {}})

           # crear buffer si no existe
            buffer_eventos.setdefault(dispositivo, {"audio": None, "imagen": None})

            async with lock:

                if tipo == "audio":

                    print("\n--- AUDIO RECIBIDO ---")
                    print(data)

                    buffer_eventos[dispositivo]["audio"] = data
                    estado_dispositivos[dispositivo]["audio"] = data

                    canal = data.get("canal")
                    if canal:
                        actualizar_dispositivo(dispositivo, canal)

                elif tipo == "imagen":

                    print("\n--- IMAGEN RECIBIDA ---")
                    print(data)

                    buffer_eventos[dispositivo]["imagen"] = data
                    estado_dispositivos[dispositivo]["imagen"] = data

                    print("\n----------------------------------------")
                    print("Dispositivo:", dispositivo)
                    print("Cantidad:", data.get("cantidad"))
                    print("Resultados:", len(data.get("resultados", [])))
                    print(data)

                # vemos si ambos datos ya existen
                audio = buffer_eventos[dispositivo]["audio"]
                imagen = buffer_eventos[dispositivo]["imagen"]

                if audio and imagen:
                    canal = audio.get("canal")
                    if canal:
                        actualizar_personas_canal(dispositivo, canal,imagen.get("cantidad", 0))
                        actualizar_audiencia_detallada(dispositivo,canal,imagen.get("resultados", []))

                        print("\n--- ESTRUCTURAS INTERNAS ---")
                        print("personas_canal:")
                        print(personas_canal)

                        print("\naudiencia_detallada:")
                        print(audiencia_detallada)

                        programa = audio.get("programa_tv")
                        inicio_programa = datetime.strptime(audio["inicio_programa"],"%H:%M:%S").time()
                        fin_programa = datetime.strptime(audio["fin_programa"],"%H:%M:%S").time()
                        actualizar_estadisticas_programa(canal, programa, inicio_programa, fin_programa, imagen.get("cantidad", 0), imagen.get("resultados", []))

                    # limpiamos estos datos del buffer para evitar saturacion innecesaria
                    buffer_eventos[dispositivo]["audio"] = None
                    buffer_eventos[dispositivo]["imagen"] = None
                    CAMBIO += 1

    except WebSocketDisconnect:
        clientes.discard(websocket)
    except Exception as e:
        print("Error websocket:", e)
        clientes.discard(websocket)

#***************************************
#--> FUNCION PARA LIMPIAR TVS INACTIVAS
#***************************************
async def limpiar():
    while True:
        try:
            # consultar estados
            async with db.acquire() as conn:
                datos = await conn.fetch(                  # devuelve todas las filas seleccionadas
                    "SELECT dispositivo_tv, estado_tv FROM dispositivos_tv_estudio"
                )

            async with lock:
                for fila in datos:
                    if not fila["estado_tv"]:
                        d = fila["dispositivo_tv"]

                        canal = dispositivo_canal.pop(d, None)

                        if canal:
                            canales_activos.get(canal, set()).discard(d)
                            personas_canal.get(canal, {}).pop(d, None)
                            audiencia_detallada.get(canal, {}).pop(d, None)

        except Exception as e:
            print("Error limpieza:", e)
        await asyncio.sleep(60)            

#***********************************************************************************
#--> FUNCION PARA ACTUALIZAR EL HISTORIAL DEL AUDIENCIA PARA LA TASA DE CRECIMIENTO
#***********************************************************************************
async def actualizar_historial_audiencia():
    while True:
        await asyncio.sleep(60)

        async with lock:
            audiencia_actual = sum(
                sum(dispositivos.values())
                for dispositivos in personas_canal.values()
            )

            historial_audiencia.append(audiencia_actual)

            if len(historial_audiencia) > 2:
                historial_audiencia.pop(0)
            print(f"[HISTORIAL] Audiencia guardada: {audiencia_actual}")
            print(f"[HISTORIAL] Historial: {historial_audiencia}")

#**************
#--> BROADCAST
#**************
async def broadcaster():
    global CAMBIO

    while True:
        await asyncio.sleep(2)
        if CAMBIO > 0:
            async with lock:
                CAMBIO = 0
                metricas = calcular_metricas()
                print(metricas)
            #--> guardar en supabase
            await guardar_metricas_bd(db, metricas)

#********************
#--> REINICIO DIARIO
#********************
async def reinicio_diario():
    global fecha_actual
    while True:
        await asyncio.sleep(60)
        nueva_fecha = datetime.now().date()
        if nueva_fecha != fecha_actual:
            async with lock:
                print("Guardando historial diario...")
                metricas = calcular_metricas()
                mejor = obtener_programa_mas_visto()
                await guardar_historial_diario(db, metricas, mejor)
                print("Limpiando tablas SQL...")
                await limpiar_tablas_bd(db)
                print("Limpiando metricas...")
                limpiar_metricas()
                print("Recargando total TVs estudio...")
                await cargar_total_tvs()
                fecha_actual = nueva_fecha
                print("Nuevo dia iniciado")

#****************************************
#--> STARTUP
#****************************************
@app.on_event("startup")
async def startup():
    global db

    db = await asyncpg.create_pool(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME", "postgres"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        ssl="require",
        min_size=5,
        max_size=20
    )

    await cargar_total_tvs()

    asyncio.create_task(broadcaster())
    asyncio.create_task(limpiar())
    asyncio.create_task(reinicio_diario())
    asyncio.create_task(actualizar_historial_audiencia())

@app.on_event("shutdown")
async def shutdown():
    await db.close()