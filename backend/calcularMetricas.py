from collections import Counter
from datetime import datetime 

#********************************************************************************************************
#--> FUNCION PARA CALCULAR EL RATING DE CADA CANAL DE TV (#Tvs activos por canal / #Tvs totales activos)
#********************************************************************************************************
def calcular_rating(canales_activos, TOTAL_TVS_ESTUDIO, lista_canales):
    rating_canales = {}
    for canal in lista_canales:
        dispositivos = canales_activos.get(canal, set())
        cantidad_tvs = len(dispositivos)
        rating = 0
        if TOTAL_TVS_ESTUDIO > 0:
            rating = (cantidad_tvs / TOTAL_TVS_ESTUDIO) * 100
        rating_canales[canal] = round(rating, 2)
    return rating_canales

#*************************************************************************************************************
#--> FUNCION PARA CALCULAR EL SHARE DE CADA CANAL DE TV (#audiencia del canal / #audiencia total activos)*100
#*************************************************************************************************************
def calcular_share(personas_canal, lista_canales):
    espectadores_totales = 0
    espectadores_por_canal = {}

    # Inicializar todos los canales en cero
    for canal in lista_canales:
        dispositivos = personas_canal.get(canal, {})
        total_personas_canal = sum(dispositivos.values())
        espectadores_por_canal[canal] = total_personas_canal
        espectadores_totales += total_personas_canal
    share_canales = {}
    for canal, total_personas_canal in espectadores_por_canal.items():
        share = 0
        if espectadores_totales > 0:
            share = (total_personas_canal / espectadores_totales) * 100
        share_canales[canal] = round(share, 2)
    return share_canales, espectadores_por_canal, espectadores_totales

#***************************************************************************************************************************************************
#--> FUNCION PARA CALCULAR LA TASA DE CRECIMIENTO DE LA AUDIENCIA ACTUAL DEL SISTEMA ((audiencia_actual-audiencia_anterior)/audiencia_anterior)*100
#    Y CANTIDAD DE DISPOSITIVOS ACTIVOS
#***************************************************************************************************************************************************
def calcular_tasa_crecimiento_y_tvs_activos(historial_audiencia, canales_activos):
    tasa_crecimiento = 0
    if len(historial_audiencia) == 2:
        audiencia_actual = historial_audiencia[-1]
        audiencia_anterior = historial_audiencia[-2]

        if audiencia_anterior > 0:
            tasa_crecimiento = ((audiencia_actual - audiencia_anterior)/ audiencia_anterior) * 100
    
    total_tvs_activas = 0
    total_tvs_activas = sum(len(dispositivos) for dispositivos in canales_activos.values())
    return tasa_crecimiento, total_tvs_activas

#*************************************************************************************************************************
#--> FUNCION PARA CALCULAR LA AUDIENCIA DETALLADA (CANTIDAD DE PERSONAS POR CANAL, %GENERO, %EMOCION, %TIPO DE PERSONAS)
#*************************************************************************************************************************
def calcular_audiencia_detallada(espectadores_por_canal, audiencia_detallada, lista_canales):
    audiencia_canales = {}

    for canal in lista_canales:
        total_personas = espectadores_por_canal.get(canal, 0)

        genero = Counter()
        emocion = Counter()
        tipo = Counter()

        dispositivos = audiencia_detallada.get(canal, {})

        for dispositivo, resultados in dispositivos.items():
            for persona in resultados:
                genero[persona.get("genero", "desconocido")] += 1
                emocion[persona.get("emocion", "desconocido")] += 1
                tipo[persona.get("edad", "desconocido")] += 1

        def pct(counter):
            if total_personas == 0:
                return {}

            return {
                k: round((v / total_personas) * 100, 2)
                for k, v in counter.items()
            }

        audiencia_canales[canal] = {
            "total_personas": total_personas,
            "genero": pct(genero),
            "emocion": pct(emocion),
            "tipo_audiencia": pct(tipo)
        }

    return audiencia_canales

#*********************************************************************************
#--> FUNCION PARA ACTUALIZAR EL PICO DE AUDIENCIA JUNTO A SU HORA POR CANAL DE TV 
#*********************************************************************************
def actualizar_pico_audiencia(espectadores_por_canal, pico_audiencia):
    ahora = datetime.now().strftime("%H:%M")                #hora:minuto donde ocurrio tal evento

    for canal, total in espectadores_por_canal.items():
        if canal not in pico_audiencia:
            pico_audiencia[canal] = {"pico": total,"hora": ahora}
        else:
            if total > pico_audiencia[canal]["pico"]:
                pico_audiencia[canal]["pico"] = total
                pico_audiencia[canal]["hora"] = ahora

#**************************************************
#--> FUNCION PARA ACTUALIZAR EL HISTORIAL DE CANAL
#**************************************************
def actualizar_historial_canal(espectadores_por_canal, historial_audiencia_canal):
    for canal, total in espectadores_por_canal.items():
        if canal not in historial_audiencia_canal:
            historial_audiencia_canal[canal] = []
        historial_audiencia_canal[canal].append(total)

        # mantenemos solo los ultimos 10
        if len(historial_audiencia_canal[canal]) > 10:
            historial_audiencia_canal[canal].pop(0)

#****************************************************************
#--> FUNCION PARA CALCULAR EL CRECIMIENTO DE AUDIENCIA POR CANAL
#****************************************************************
def calcular_crecimiento_por_canal(historial_audiencia_canal):
    crecimiento = {}

    for canal, historial in historial_audiencia_canal.items():
        if len(historial) >= 2:
            anterior = historial[-2]
            actual = historial[-1]

            if anterior > 0:
                crecimiento[canal] = round(((actual - anterior) / anterior) * 100, 2)
            else:
                crecimiento[canal] = 0
        else:
            crecimiento[canal] = 0
    return crecimiento

#*************************************************************
#--> FUNCION PARA CALCULAR EL PROMEDIO DE AUDIENCIA POR CANAL 
#*************************************************************
def calcular_promedio_ponderado_por_canal(historial_audiencia_canal):
    promedio = {}
    for canal, historial in historial_audiencia_canal.items():
        if not historial:
            promedio[canal] = 0
            continue

        suma_ponderada = 0
        suma_pesos = 0
        peso = 1                                            # el ultimo dato es el mas importante

        for valor in historial:                             # recorremos del mas antiguo al mas reciente
            suma_ponderada += valor * peso
            suma_pesos += peso
            peso += 1
        promedio[canal] = round(suma_ponderada / suma_pesos, 2)
    return promedio

#***************************************************************************************************************************
#--> FUNCION PARA OBTENER EL GENERO DOMINANTE, EMOCION DOMINANTE, TIPO DE AUDIENCIA DOMINANTE DEL PROGRAMA DE TV EN EMISION
#***************************************************************************************************************************
def obtener_programas_dominantes(estadisticas_programa):
    resultado = {}

    for canal, programas in estadisticas_programa.items():
        resultado[canal] = {}

        for programa, datos in programas.items():
            #--> GENERO DOMINANTE
            total_genero = sum(datos["genero"].values())
            if total_genero > 0:
                genero_dom, cantidad_genero = datos["genero"].most_common(1)[0]
                porcentaje_genero = round((cantidad_genero / total_genero) * 100, 2)
                genero_final = f"{genero_dom} ({porcentaje_genero}%)"
            else:
                genero_final = "sin datos"

            #--> EMOCION DOMINANTE
            total_emocion = sum(datos["emocion"].values())
            if total_emocion > 0:
                emocion_dom, cantidad_emocion = datos["emocion"].most_common(1)[0]
                porcentaje_emocion = round((cantidad_emocion / total_emocion) * 100, 2)
                emocion_final = f"{emocion_dom} ({porcentaje_emocion}%)"
            else:
                emocion_final = "sin datos"

            #--> TIPO AUDIENCIA DOMINANTE
            total_tipo = sum(datos["tipo_audiencia"].values())
            if total_tipo > 0:
                tipo_dom, cantidad_tipo = datos["tipo_audiencia"].most_common(1)[0]
                porcentaje_tipo = round((cantidad_tipo / total_tipo) * 100, 2)
                tipo_final = f"{tipo_dom} ({porcentaje_tipo}%)"
            else:
                tipo_final = "sin datos"

            #--> RESULTADO FINAL
            resultado[canal][programa] = {
                "promedio_ponderado": datos["promedio_programa"],
                "genero_dominante": genero_final,
                "emocion_dominante": emocion_final,
                "tipo_audiencia_dominante": tipo_final
            }
    return resultado