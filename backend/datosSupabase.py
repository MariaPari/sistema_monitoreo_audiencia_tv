from datetime import datetime 
import json

#****************************************************************************
#--> GUARDAR METRICAS GENERADAS EN EL BACKEND A LA BASE DE DATOS EN SUPABASE
#****************************************************************************
async def guardar_metricas_bd(db, metricas):

    rating_por_canal = metricas["rating"]
    share_por_canal = metricas["share"]
    audiencia_actual = metricas["audiencia_actual"]
    tasa_crecimiento = metricas["tasa_crecimiento"]
    tvs_activas = metricas["tvs_activas"]
    total_tvs_estudio = metricas["total_tvs_estudio"]
    audiencia_detallada_canal = metricas["audiencia_detallada"]
    pico_audiencia_por_canal = metricas["pico_audiencia_por_canal"]
    tasa_crecimiento_por_canal = metricas["crecimiento_por_canal"]
    promedio_ponderado_por_canal = metricas["promedio_ponderado_por_canal"]
    metrica_programa_tv = metricas["metricas_programa"]

    #print("\n==============================")
    #print("METRICAS RECIBIDAS EN guardar_metricas_bd")
    #print(json.dumps(metricas, indent=4, ensure_ascii=False))
    #print("==============================\n")

    async with db.acquire() as conn:
        async with conn.transaction():
            for canal in rating_por_canal.keys():

                #--> LLENADO DE LA TABLA metricas_canales_tv
                await conn.execute(
                    """
                    INSERT INTO metricas_canales_tv(
                        canal_tv,
                        rating_canal,
                        share_canal,
                        audiencia_actual,
                        pico_audiencia,
                        hora_pico,
                        tasa_crecimiento_audiencia,
                        promedio_ponderado_audiencia
                    )

                    VALUES($1,$2,$3,$4,$5,$6,$7,$8)

                    ON CONFLICT (canal_tv)

                    DO UPDATE SET
                        rating_canal = EXCLUDED.rating_canal,
                        share_canal = EXCLUDED.share_canal,
                        audiencia_actual = EXCLUDED.audiencia_actual,
                        pico_audiencia = EXCLUDED.pico_audiencia,
                        hora_pico = EXCLUDED.hora_pico,
                        tasa_crecimiento_audiencia = EXCLUDED.tasa_crecimiento_audiencia,
                        promedio_ponderado_audiencia = EXCLUDED.promedio_ponderado_audiencia
                    """,

                    canal,
                    rating_por_canal.get(canal, 0),
                    share_por_canal.get(canal, 0),
                    audiencia_detallada_canal.get(canal, {}).get("total_personas", 0),
                    pico_audiencia_por_canal.get(canal, {}).get("pico", 0),
                    pico_audiencia_por_canal.get(canal, {}).get("hora", ""),
                    tasa_crecimiento_por_canal.get(canal, 0),
                    promedio_ponderado_por_canal.get(canal, 0)
                )

                #--> LLENADO DE LA TABLA genero_audiencia_tv
                await conn.execute(
                    """
                    INSERT INTO genero_audiencia_tv(
                        canal_tv,
                        hombre,
                        mujer
                    )

                    VALUES($1,$2,$3)

                    ON CONFLICT (canal_tv)

                    DO UPDATE SET
                        hombre = EXCLUDED.hombre,
                        mujer = EXCLUDED.mujer
                    """,

                    canal,
                    audiencia_detallada_canal.get(canal, {}).get("genero", {}).get("Masculino", 0),
                    audiencia_detallada_canal.get(canal, {}).get("genero", {}).get("Femenino", 0)
                )

                #--> LLENADO DE LA TABLA emociones_audiencia_tv
                await conn.execute(
                    """
                    INSERT INTO emociones_audiencia_tv(
                        canal_tv,
                        feliz,
                        triste,
                        neutral,
                        enojado,
                        miedo,
                        sorpresa,
                        asco
                    )

                    VALUES($1,$2,$3,$4,$5,$6,$7,$8)

                    ON CONFLICT (canal_tv)

                    DO UPDATE SET
                        feliz = EXCLUDED.feliz,
                        triste = EXCLUDED.triste,
                        neutral = EXCLUDED.neutral,
                        enojado = EXCLUDED.enojado,
                        miedo = EXCLUDED.miedo,
                        sorpresa = EXCLUDED.sorpresa,
                        asco = EXCLUDED.asco
                    """,

                    canal,
                    audiencia_detallada_canal.get(canal, {}).get("emocion", {}).get("feliz", 0),
                    audiencia_detallada_canal.get(canal, {}).get("emocion", {}).get("triste", 0),
                    audiencia_detallada_canal.get(canal, {}).get("emocion", {}).get("neutral", 0),
                    audiencia_detallada_canal.get(canal, {}).get("emocion", {}).get("enojado", 0),
                    audiencia_detallada_canal.get(canal, {}).get("emocion", {}).get("miedo", 0),
                    audiencia_detallada_canal.get(canal, {}).get("emocion", {}).get("sorpresa", 0),
                    audiencia_detallada_canal.get(canal, {}).get("emocion", {}).get("asco", 0)
                )

                #--> LLENADO DE LA TABLA tipo_audiencia_tv
                await conn.execute(
                    """
                    INSERT INTO tipo_audiencia_tv(
                        canal_tv,
                        infantil,
                        adolescente,
                        adulto,
                        adulto_joven,
                        adulto_mayor
                    )

                    VALUES($1,$2,$3,$4,$5,$6)

                    ON CONFLICT (canal_tv)

                    DO UPDATE SET
                        infantil = EXCLUDED.infantil,
                        adolescente = EXCLUDED.adolescente,
                        adulto = EXCLUDED.adulto,
                        adulto_joven = EXCLUDED.adulto_joven,
                        adulto_mayor = EXCLUDED.adulto_mayor
                    """,

                    canal,
                    audiencia_detallada_canal.get(canal, {}).get("tipo_audiencia", {}).get("infantil", 0),
                    audiencia_detallada_canal.get(canal, {}).get("tipo_audiencia", {}).get("adolescente", 0),
                    audiencia_detallada_canal.get(canal, {}).get("tipo_audiencia", {}).get("adulto", 0),
                    audiencia_detallada_canal.get(canal, {}).get("tipo_audiencia", {}).get("adulto_joven", 0),
                    audiencia_detallada_canal.get(canal, {}).get("tipo_audiencia", {}).get("adulto_mayor", 0)
                )

                #--> LLENADO DE LA TABLA metricas_programas_tv
                for programa, datos_programa in metrica_programa_tv.get(canal, {}).items():
                    await conn.execute(
                        """
                        INSERT INTO metricas_programas_tv(
                            canal_tv,
                            programa_tv,
                            audiencia_promedio_ponderada,
                            genero_dominante,
                            emocion_dominante,
                            tipo_audiencia_dominante
                        )

                        VALUES($1,$2,$3,$4,$5,$6)

                        ON CONFLICT (canal_tv, programa_tv)

                        DO UPDATE SET
                            audiencia_promedio_ponderada = EXCLUDED.audiencia_promedio_ponderada,
                            genero_dominante = EXCLUDED.genero_dominante,
                            emocion_dominante = EXCLUDED.emocion_dominante,
                            tipo_audiencia_dominante = EXCLUDED.tipo_audiencia_dominante
                        """,

                        canal,
                        programa,
                        datos_programa.get("promedio_ponderado", 0),
                        datos_programa.get("genero_dominante", "--"),
                        datos_programa.get("emocion_dominante", "--"),
                        datos_programa.get("tipo_audiencia_dominante", "--")
                    )

            #--> LLENADO DE LA TABLA metricas_generales_tv
            await conn.execute(
                """
                INSERT INTO metricas_generales_tv(
                        id,
                        audiencia_actual,
                        tasa_crecimiento,
                        tvs_activas,
                        tvs_totales
                )

                VALUES($1,$2,$3,$4,$5)

                ON CONFLICT (id)

                DO UPDATE SET
                    audiencia_actual = EXCLUDED.audiencia_actual,
                    tasa_crecimiento = EXCLUDED.tasa_crecimiento,
                    tvs_activas = EXCLUDED.tvs_activas,
                    tvs_totales = EXCLUDED.tvs_totales
                """,

                1,
                audiencia_actual,
                tasa_crecimiento,
                tvs_activas,
                total_tvs_estudio
            )

#******************************************
#--> FUNCION PARA GUARDAR HISTORIAL DIARIO
#******************************************
async def guardar_historial_diario(db, metricas, mejor):
    if not mejor["programa"]:
        return

    promedio_general = 0
    if metricas["promedio_ponderado_por_canal"]:
        promedio_general = round(sum(metricas["promedio_ponderado_por_canal"].values())/len(metricas["promedio_ponderado_por_canal"]),2)

    pico_total = max([v["pico"] for v in metricas["pico_audiencia_por_canal"].values()],default=0)

    canal_mas_visto = None
    rating_maximo = 0

    if metricas["rating"]:
        canal_mas_visto = max(metricas["rating"],key=metricas["rating"].get)
        rating_maximo = metricas["rating"][canal_mas_visto]

    share_maximo = max(metricas["share"].values(), default=0)

    async with db.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO historial_metricas_diarias(
                fecha,
                audiencia_promedio_general,
                canal_mas_visto,
                rating_maximo,
                share_maximo,
                programa_mas_visto,
                canal_programa_mas_visto,
                promedio_programa_mas_visto,
                genero_dominante_programa,
                emocion_dominante_programa,
                tipo_audiencia_dominante_programa,
                pico_audiencia_total,
                total_tvs_activas,
                resumen_canales,
                resumen_programas
            )

            VALUES(
                $1,$2,$3,$4,$5,
                $6,$7,$8,$9,$10,
                $11,$12,$13,$14,$15
            )
            """,

            datetime.now().date(),
            promedio_general,
            canal_mas_visto,
            rating_maximo,
            share_maximo,
            mejor["programa"],
            mejor["canal"],
            mejor["promedio"],
            mejor["datos"]["genero_dominante"],
            mejor["datos"]["emocion_dominante"],
            mejor["datos"]["tipo_audiencia_dominante"],
            pico_total,
            metricas["tvs_activas"],
            json.dumps(metricas["audiencia_detallada"]),
            json.dumps(metricas["metricas_programa"])
        )

#**************************************
#--> LIMPIAR TABLAS SQL CADA NUEVO DIA
#**************************************
async def limpiar_tablas_bd(db):
    async with db.acquire() as conn:
        await conn.execute("""
            TRUNCATE TABLE
                metricas_canales_tv,
                genero_audiencia_tv,
                emociones_audiencia_tv,
                tipo_audiencia_tv,
                metricas_programas_tv,
                metricas_generales_tv
            RESTART IDENTITY
        """)