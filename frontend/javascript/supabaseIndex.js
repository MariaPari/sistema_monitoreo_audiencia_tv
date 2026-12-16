//***************************************************
//--> DATOS OBTENIDOS DE LAS TABLAS PARA EL FRONTEND  cargarDispositivos
//***************************************************
window.estado = window.estado || {
    rating_canales: {},
    share_canales: {},
    dispositivos: [],
    dispositivos_estudio: [],
    dispositivosMapa: [],
    total_personas: 0,
    total_tvs: 0,
    total_tvs_activos: 0,
    tasa_crecimiento_audiencia: 0,

    audiencia_actual_por_canal: {},
    pico_audiencia_por_canal: {},
    hora_pico_audiencia_canal: {},
    tasa_crecimiento_audiencia_canal: {},
    promedio_ponderado_audiencia_canal: {},
    genero_por_canal: {},
    emociones_por_canal: {},
    tipo_audiencia_por_canal: {},
    programacion_por_canal: {}
};

const SUPABASE_URL = "https://tzgzlodfyaujylrfsfrf.supabase.co";
const SUPABASE_ANON_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InR6Z3psb2RmeWF1anlscmZzZnJmIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODIzNTQwODMsImV4cCI6MjA5NzkzMDA4M30.GznEnahzty3VPtFLpUVGZfS-2NubJPQHUbVvVfX66TY";

const supabaseClient = supabase.createClient(
    SUPABASE_URL,
    SUPABASE_ANON_KEY 
);

//--> FUNCION PARA OBTENER LAS METRICAS DE CADA CANAL
async function cargarRatingShareCanales() {
    const { data, error } = await supabaseClient
        .from("metricas_canales_tv")
        .select("canal_tv, rating_canal, share_canal, audiencia_actual, pico_audiencia, hora_pico, tasa_crecimiento_audiencia, promedio_ponderado_audiencia");

    if (error) {
        console.error(error);
        return;
    }

    const rating = {};
    const share = {};
    const audiencia_actual = {};
    const pico_audiencia_canal = {};
    const hora_pico_audiencia = {};
    const tasa_crecimiento_canal = {};
    const promedio_audiencia_canal = {};

    data.forEach(row => {
        rating[row.canal_tv] = row.rating_canal;
        share[row.canal_tv] = row.share_canal;
        audiencia_actual[row.canal_tv] = row.audiencia_actual;
        pico_audiencia_canal[row.canal_tv] = row.pico_audiencia;
        hora_pico_audiencia[row.canal_tv] = row.hora_pico;
        tasa_crecimiento_canal[row.canal_tv] = row.tasa_crecimiento_audiencia;
        promedio_audiencia_canal[row.canal_tv] = row.promedio_ponderado_audiencia;
    });

    window.estado.rating_canales = rating;
    window.estado.share_canales = share;
    window.estado.audiencia_actual_por_canal = audiencia_actual;
    window.estado.pico_audiencia_por_canal = pico_audiencia_canal;
    window.estado.hora_pico_audiencia_canal = hora_pico_audiencia;
    window.estado.tasa_crecimiento_audiencia_canal = tasa_crecimiento_canal;
    window.estado.promedio_ponderado_audiencia_canal = promedio_audiencia_canal;
}

//--> FUNCION PARA OBTENER LA LATITUD Y LONGITUD DE CADA DISPOSITIVO (PARA LA ACTUALIZACION DEL MAPA)
async function cargarDispositivos() {
    const { data, error } = await supabaseClient
        .from("dispositivos_tv_estudio")
        .select("*");

    if (error) {
        console.error("Error cargando dispositivos:", error);
        return;
    }

    window.estado.dispositivos_estudio = (data || []).map(d => ({
        id: d.dispositivo_tv,
        direccion: d.direccion,
        responsable: d.nombre_responsable,
        telefono: d.celular_responsable,
        fechaInstalacion: d.fecha_instalacion,
        latitud: d.latitud,
        longitud: d.longitud,

        // Convertir booleano a texto
        estado: d.estado_tv ? "En Línea" : "Fuera de Línea",

        // Estado de sensores
        camara: (d.estado_sensores === 1 || d.estado_sensores === 3)? "Correcto" : "Error",
        microfono: (d.estado_sensores === 2 || d.estado_sensores === 3)? "Correcto" : "Error"
    }));

    // Para el mapa solo los dispositivos activos
    window.estado.dispositivosMapa = window.estado.dispositivos_estudio
        .filter(d => d.estado === "En Línea")
        .map(d => ({
            dispositivo_tv: d.id,
            latitud: d.latitud,
            longitud: d.longitud
        }));
}

//--> FUNCION PARA OBTENER AUDIENCIA ACTUAL, TOTAL TVS, TVS ACTIVOS Y TASA DE CRECIMIENTO DE AUDIENCIA
async function datosGlobalesTv() {
    const { data, error } = await supabaseClient
        .from("metricas_generales_tv")
        .select("audiencia_actual, tasa_crecimiento, tvs_activas, tvs_totales")
        .single(); 

    if (error) {
        console.error("Error cargando datos globales:", error);
        return;
    }

    window.estado.total_personas = data.audiencia_actual;
    window.estado.total_tvs = data.tvs_totales;
    window.estado.total_tvs_activos = data.tvs_activas;
    window.estado.tasa_crecimiento_audiencia = data.tasa_crecimiento;
}

//--> FUNCION PARA OBTENER LOS GENEROS DE CADA CANAL
async function obtenerGeneroCanal() {
    const { data, error } = await supabaseClient
        .from("genero_audiencia_tv")
        .select("canal_tv, hombre, mujer");

    if (error) {
        console.error(error);
        return;
    }

    const genero_canal_tv = {};

    data.forEach(row => {
        genero_canal_tv[row.canal_tv] = [row.mujer,row.hombre];
    });
    window.estado.genero_por_canal = genero_canal_tv;
}

//--> FUNCION PARA OBTENER LAS EMOCIONES DE CADA CANAL
async function obtenerEmocionesCanal() {
    const { data, error } = await supabaseClient
        .from("emociones_audiencia_tv")
        .select("canal_tv, feliz, triste, neutral, enojado, miedo, sorpresa, asco");

    if (error) {
        console.error(error);
        return;
    }

    const emociones_canal_tv = {};

    data.forEach(row => {
        emociones_canal_tv[row.canal_tv] = [row.feliz,row.triste,row.neutral,row.enojado,row.miedo,row.sorpresa,row.asco];
    });
    window.estado.emociones_por_canal = emociones_canal_tv;
}

//--> FUNCION PARA OBTENER EL TIPO DE AUDIENCIA DE CADA CANAL
async function obtenerEdadesCanal() {
    const { data, error } = await supabaseClient
        .from("tipo_audiencia_tv")
        .select("canal_tv, infantil, adolescente, adulto_joven, adulto, adulto_mayor");

    if (error) {
        console.error(error);
        return;
    }

    const edades_canal_tv = {};

    data.forEach(row => {
        edades_canal_tv[row.canal_tv] = [row.infantil,row.adolescente,row.adulto_joven,row.adulto,row.adulto_mayor];
    });
    window.estado.tipo_audiencia_por_canal = edades_canal_tv;
}

//--> FUNCION PARA OBTENER LA PROGRAMACION DE CADA CANAL
async function obtenerProgramacionCanal() {
    const diaActual = new Date().getDay();
    const hoy = new Date();
    const hoyStr = hoy.toISOString().split("T")[0];

    const { data, error } = await supabaseClient
        .from("programacion_tv")
        .select(`
            id,
            nombre_canal,
            programa_tv,
            tipo_programa,
            dia_semana,
            inicio,
            fin,

            metricas_programas_tv (
                audiencia_promedio_ponderada,
                genero_dominante,
                emocion_dominante,
                tipo_audiencia_dominante
            )
        `)
        .eq("dia_semana", diaActual)
        .order("inicio", { ascending: true });

    if (error) {
        console.error(error);
        return;
    }

    const programacion_canal_tv = {};
    data.forEach((row, index) => {
        // --> crear canal si no existe
        if (!programacion_canal_tv[row.nombre_canal]) {
            programacion_canal_tv[row.nombre_canal] = {
                programas: []
            };
        }
        // --> obtener metrica relacionada
        const metrica = row.metricas_programas_tv?.[0];

        // --> timestamps
        const startTime = new Date(`${hoyStr}T${row.inicio}`).getTime();
        let endTime = new Date(`${hoyStr}T${row.fin}`).getTime();

        // Si termina despues de la medianoche, sumar un dia
        if (endTime <= startTime) {
            endTime += 24 * 60 * 60 * 1000;
        }

        // --> horario legible
        const horarioTexto = `${formatearHora(row.inicio)} - ${formatearHora(row.fin)}`;

        // --> agregar programa
        programacion_canal_tv[row.nombre_canal].programas.push({
            id: `prog_${String(index + 1)}`,
            title: row.programa_tv,
            tipo: row.tipo_programa,
            start: startTime,
            end: endTime,
            horariosEmision: [horarioTexto],
            generoDominante: metrica?.genero_dominante || "--",
            emocionDominante: metrica?.emocion_dominante || "--",
            publicoDominante: metrica?.tipo_audiencia_dominante || "--",
            promedio: metrica?.audiencia_promedio_ponderada || "--"
        });
    });

    //--> PRUEBA PARA VER CUANTOS PROGRAMAS POR CANAL ESTA TRAENDO DE LA BASE DE DATOS
    //Object.entries(programacion_canal_tv).forEach(([canal, datos]) => {
    //    console.log(canal, "=>", datos.programas.length, "programas");
    //});

    window.estado.programacion_por_canal = programacion_canal_tv;
}

function formatearHora(hora24) {
    const [horas, minutos] = hora24.split(":");
    let h = parseInt(horas);
    const ampm = h >= 12 ? "PM" : "AM";
    h = h % 12;
    if (h === 0) h = 12;
    return `${String(h).padStart(2, "0")}:${minutos} ${ampm}`;
}

//--> FUNCION PARA ACTUALIZAR EN TIEMPO REAL EL RATING Y SHARE DE CADA CANAL DE TV CADA QUE SE DETECTE UN CAMBIO EN LA BASE DE DATOS
function realtimeCanales() {
    supabaseClient
        .channel('metricas_canales_tv')
        .on(
            'postgres_changes',
            {
                event: '*',
                schema: 'public',
                table: 'metricas_canales_tv'
            },
            async () => {
                await cargarRatingShareCanales();
                window.onBackendUpdate?.();
            }
        )
        .subscribe();
}

//--> FUNCION PARA ACTUALIZAR EN TIEMPO REAL LOS DISPOSITIVOS CONECTADOS(PARA EL MAPA)
function realtimeDispositivos() {
    supabaseClient
        .channel('dispositivos_tv_estudio')
        .on(
            'postgres_changes',
            {
                event: '*',
                schema: 'public',
                table: 'dispositivos_tv_estudio'
            },
            async () => {
                await cargarDispositivos();
                window.onBackendUpdate?.();
            }
        )
        .subscribe();
}

//--> FUNCION PARA ACTUALIZAR EN TIEMPO REAL LA AUDIENCIA ACTUAL, TVS ACTIVAS, TVS TOTALES Y CRECIMIENTO DE AUDIENCIA 
function realtimeGlobales() {
    supabaseClient
        .channel('metricas_generales_tv')
        .on(
            'postgres_changes',
            {
                event: '*',
                schema: 'public',
                table: 'metricas_generales_tv'
            },
            async () => {
                await datosGlobalesTv();
                window.onBackendUpdate?.();           //avisa del cambio al frontend principal
            }
        )
        .subscribe();
}

//--> FUNCION PARA ACTUALIZAR EN TIEMPO REAL LOS GENEROS DE CADA CANAL
async function realTimeobtenerGeneroCanal() {
    supabaseClient
        .channel('genero_audiencia_tv')
        .on(
            'postgres_changes',
            {
                event: '*',
                schema: 'public',
                table: 'genero_audiencia_tv'
            },
            async () => {
                await obtenerGeneroCanal();
                window.onBackendUpdate?.();           //avisa del cambio al frontend principal
            }
        )
        .subscribe();
}

//--> FUNCION PARA ACTUALIZAR EN TIEMPO REAL LAS EMOCIONES DE CADA CANAL
async function realTimeobtenerEmocionesCanal() {
    supabaseClient
        .channel('emociones_audiencia_tv')
        .on(
            'postgres_changes',
            {
                event: '*',
                schema: 'public',
                table: 'emociones_audiencia_tv'
            },
            async () => {
                await obtenerEmocionesCanal();
                window.onBackendUpdate?.();           //avisa del cambio al frontend principal
            }
        )
        .subscribe();
}

//--> FUNCION PARA ACTUALIZAR EN TIEMPO REAL EL TIPO DE AUDIENCIA DE CADA CANAL
async function realTimeobtenerEdadesCanal() {
    supabaseClient
        .channel('tipo_audiencia_tv')
        .on(
            'postgres_changes',
            {
                event: '*',
                schema: 'public',
                table: 'tipo_audiencia_tv'
            },
            async () => {
                await obtenerEdadesCanal();
                window.onBackendUpdate?.();           //avisa del cambio al frontend principal
            }
        )
        .subscribe();
}

//--> FUNCION PARA ACTUALIZAR EN TIEMPO REAL LOS PROGRAMAS DE CADA CANAL
async function realTimeobtenerProgramasCanal() {
    supabaseClient
        .channel('programacion_tv')
        .on(
            'postgres_changes',
            {
                event: '*',
                schema: 'public',
                table: 'programacion_tv'
            },
            async () => {
                await obtenerProgramacionCanal();
                window.onBackendUpdate?.();           //avisa del cambio al frontend principal
            }
        )
        .subscribe();
}