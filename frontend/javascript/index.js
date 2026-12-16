//****************************** 
//index.js - FRONTEND PRINCIPAL
//******************************

//--> CONFIGURACION DE CANALES
const orden_canales = [
    "unitel",
    "bolivision",
    "atb",
    "redUno",
    "tvu"
];

//--> Funcion para mostrar la hora 
function actualizarHora() {
    const ahora = new Date();

    const fecha = ahora.toLocaleDateString('es-ES', {
        weekday: 'long',
        year: 'numeric',
        month: 'long',
        day: 'numeric'
    });

    const hora = ahora.toLocaleTimeString('es-ES');

    document.getElementById("clock").innerHTML =
        `<div>${fecha}</div><div>${hora}</div>`;
}

setInterval(actualizarHora, 1000);
actualizarHora();

//--> Parametros para mostrar el mapa
let map = L.map('map').setView([-16.5, -68.15], 12);

const CARTO_API_KEY = 'cb1_5its_1_d94d3deb262ed8275f0da9a1';

L.tileLayer(
    `https://basemaps.cartocdn.com/rastertiles/dark_all/{z}/{x}/{y}{r}.png?key=${CARTO_API_KEY}`,
    {
        attribution: '&copy; OpenStreetMap contributors &copy; CARTO',
        maxZoom: 20
    }
).addTo(map);

let marcadores = {};           //dispositivos conectados
let marcadores_anteriores = new Set();

const canales = {
        unitel: {
            nombre: "UNITEL",
            color: "#dc2626",
            actual: 0
        },

        bolivision: {
            nombre: "BOLIVISIÓN",
            color: "#1d4ed8",
            actual: 0
        },

        atb: {
            nombre: "ATB",
            color: "#8f8d20",
            actual: 0
        },

        redUno: {
            nombre: "RED UNO",
            color: "#f97316",
            actual: 0
        },

        tvu: {
            nombre: "TVU",
            color: "#ec4899",
            actual: 0
        }
};
const puntos_maximos = 360; // 6 horas

/* Formato de la hora (ejex de la grafica) */
function formato_tiempo(dato) {
    let hh = String(dato.getHours()).padStart(2,'0');
    let mm = String(dato.getMinutes()).padStart(2,'0');
    let ss = String(dato.getSeconds()).padStart(2,'0');
    return `${hh}:${mm}:${ss}`;
}

/* Generar un punto inicial al iniciar la simulacion */
const labels = [];
const datasets = Object.keys(canales).map(key => {
        const ch = canales[key];
        return {
            label: ch.nombre,
            data: [ch.actual], // empieza con 1 solo valor
            borderColor: ch.color,
            backgroundColor: ch.color + "22",
            borderWidth: 2,
            fill: true,
            tension: 0.4,
            pointRadius: 0
        };
});

// label inicial
labels.push(formato_tiempo(new Date()));

/* creamos la grafica */
const ctx = document.getElementById("zappingChart");
const zappingChart = new Chart(ctx, {
        type: "line",
        data: {labels: labels,datasets: datasets},

        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: {duration: 400},

            interaction: {mode: 'index',intersect: false},

            plugins: {
                legend: {
                    labels: {
                        color: 'white'
                    }
                }
            },

            scales: {
                x: {
                    ticks: {
                        color: 'white',
                        maxRotation: 90,   // inclina las horas
                        minRotation: 45,   // inclinacion base
                        autoSkip: true,    // evita saturacion
                        maxTicksLimit: 40  // maS etiquetas visibles
                    },
                    grid: {
                        color: 'rgba(255,255,255,0.05)'
                    }
                },

                y: {
                    min: 0,
                    max: 10,
                    ticks: {color: 'white'},
                    grid: {color: 'rgba(255,255,255,0.05)'}
                }
            }
        }
});

// actualizamos los valores numericos que se ven en pantalla
function actualizar_stats() {
    document.getElementById("tvs_totales").innerText = window.estado.total_tvs;
    document.getElementById("tvs_activos").innerText = window.estado.total_tvs_activos;
    document.getElementById("total_audiencia").innerText = window.estado.total_personas;
    document.getElementById("tasa_crecimiento_audiencia").innerText = (window.estado.tasa_crecimiento_audiencia ?? 0) + "%";
}

/* funcion para actualizar las tarjetas de los rating */
function actualizar_tarjetas_rating() {
        const rating_canales = window.estado.rating_canales ?? {};
        const share_canales = window.estado.share_canales ?? {};
        const ids = ["unitel", "bolivision", "atb", "redUno", "tvu"];
        ids.forEach(id => {
            document.getElementById("rating-" + id).innerText =
                Number(rating_canales[id] ?? 0).toFixed(1);

            document.getElementById("share-" + id).innerText =
                `${Number(share_canales[id] ?? 0).toFixed(1)} %`;
        });
        document.getElementById('current-time-header').innerText =
            zappingChart.data.labels.at(-1) ?? "";
}

/* Funcion para actualizar la grafica */
function actualizar_grafica() {
        if (!zappingChart || !zappingChart.canvas) return;
        const ahora = new Date();
        // nuevo label
        zappingChart.data.labels.push(formato_tiempo(ahora));

        // nuevos datos por canal
        zappingChart.data.datasets.forEach((dataset, index) => {
            const key = orden_canales[index];
            let valor_backend = window.estado?.canales?.[key];
            let valor_anterior = dataset.data[dataset.data.length - 1];
            let nuevo_valor = valor_backend;

            if (nuevo_valor === undefined || nuevo_valor === null) {
                nuevo_valor = valor_anterior ?? 0;
            }

            // asegurar numero valido
            nuevo_valor = Number(nuevo_valor);
            if (isNaN(nuevo_valor)) nuevo_valor = 0;

            dataset.data.push(nuevo_valor.toFixed(1));
        });

        // mantenemos solo 6 horas (360 puntos) en pantalla (eliminamos valores antiguos)
        if (zappingChart.data.labels.length > puntos_maximos) {
            zappingChart.data.labels.shift();

            zappingChart.data.datasets.forEach(ds => {
                ds.data.shift();
            });
        }

        // actualizamos grafica
        zappingChart.update();
        actualizar_tarjetas_rating();
}

//--> Funcion para actualizar el mapa
function actualizar_mapa(users){

        //--> PRUEBA PARA VER QUE DISPOSITIVOS SE MOSTRARAN EN PANTALLA
        //console.log(users);
      
        let activo = new Set();

        users.forEach(u => {
            activo.add(u.dispositivo_tv);

            let marcador_nuevo = !marcadores_anteriores.has(u.dispositivo_tv);

            if(u.latitud && u.longitud){

                if(!marcadores[u.dispositivo_tv]){

                    marcadores[u.dispositivo_tv] = L.circleMarker(
                        [u.latitud, u.longitud],
                        {
                            radius: marcador_nuevo ? 12 : 7,
                            color: marcador_nuevo ? "#00ffcc" : "#00ff88",
                            fillColor: "#00ffcc",
                            fillOpacity: 0.8
                        }
                    ).addTo(map);

                    if(marcador_nuevo){
                        marcadores[u.dispositivo_tv]
                        .bindPopup("<div style='font-size:30px; text-align:center;'>📺</div>").openPopup();

                        setTimeout(() => {
                            if(marcadores[u.dispositivo_tv]){
                                marcadores[u.dispositivo_tv].setStyle({
                                    radius: 7,
                                    color:"#00ff88",
                                    fillColor:"#00ff88"
                                });
                            }
                        }, 2000);
                    }

                } else {
                    marcadores[u.dispositivo_tv].setLatLng([u.latitud, u.longitud]);
                }
            }
        });

        marcadores_anteriores = new Set(users.map(u => u.dispositivo_tv));

        // quitamos dispositivos desconectados
        Object.keys(marcadores).forEach(id => {
            if(!activo.has(id)){
                map.removeLayer(marcadores[id]);
                delete marcadores[id];
            }
        });
}

function reconstruirGrafica(data) {
    zappingChart.data.labels = [];
    orden_canales.forEach((_, i) => {
        zappingChart.data.datasets[i].data = [];
    });

    data.forEach(row => {
        const partes = row.id.split(" ");
        const soloHora = partes[1];
        zappingChart.data.labels.push(soloHora);

        zappingChart.data.datasets[0].data.push(row.unitel);
        zappingChart.data.datasets[1].data.push(row.bolivision);
        zappingChart.data.datasets[2].data.push(row.atb);
        zappingChart.data.datasets[3].data.push(row.redUno);
        zappingChart.data.datasets[4].data.push(row.tvu);
    });
    zappingChart.update();
}

async function guardarPunto() {
    const ahora = new Date();
    const hora = ahora.toLocaleTimeString("es-BO", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false
    });

    const fecha = ahora.toLocaleDateString("sv-SE");
    const id = `${fecha} ${hora}`;
    const rating = window.estado.rating_canales ?? {};

    const { error } = await supabaseClient
        .from("historial_rating_tiempo")
        .upsert({
            id: id,
            unitel: rating.unitel ?? 0,
            bolivision: rating.bolivision ?? 0,
            atb: rating.atb ?? 0,
            redUno: rating.redUno ?? 0,
            tvu: rating.tvu ?? 0
        });
    if (error) {
        console.error(error);
    }
}

async function cargarHistorial() {
    const { data, error } = await supabaseClient
        .from("historial_rating_tiempo")
        .select("*")
        .order("id", { ascending: true });

    if (error) {
        console.error(error);
        return;
    }
    reconstruirGrafica(data);
}

//--> Funcion para mostrar en pantalla deacuerdo a lo que el usuario presione
function mostrarVista(vista, canal = null) {

    document.getElementById("view-dashboard").style.display = "none";
    document.getElementById("view-contenido_canal").style.display = "none";
    document.getElementById("view-contenido_dispositivos").style.display = "none";

    if (vista === "dashboard") {
        document.getElementById("view-dashboard").style.display = "grid";
        window.onBackendUpdate();
    }

    if (vista === "contenido_canal" && canal) {
        document.getElementById("view-contenido_canal").style.display = "block";
        cargar_contenido_canal(canal);
    }

    if (vista === "contenido_dispositivos") {
        document.getElementById("view-contenido_dispositivos").style.display = "block";
        cargar_contenido_dispositivos();
    }
}

//--> Funcion para volver a la pantalla principal
function volver() {
    document.getElementById("view-dashboard").style.display = "grid";
    document.getElementById("view-contenido_canal").style.display = "none";
    document.getElementById("view-contenido_dispositivos").style.display = "none";
}

//--> Iniciamos el programa con la pantalla
document.getElementById("view-dashboard").style.display = "grid";

//***************************
// FUNCION CENTRAL (SYNC UI)
//*************************** 
window.onBackendUpdate = function () {
    if (!document.getElementById("view-dashboard")) return;
    actualizar_stats();
    actualizar_tarjetas_rating();
    if (zappingChart) {
        actualizar_grafica();
    }
    actualizar_mapa(window.estado.dispositivosMapa);
    guardarPunto();   // guardar siempre
};

//************** 
// EXPORTAR CSV
//************** 
async function descargarCSV() {
    const { data, error } = await supabaseClient
        .from("historial_metricas_diarias")
        .select("*");

    if (error) {
        console.error("Error al obtener datos:", error);
        return;
    }

    if (!data || data.length === 0) {
        alert("No hay datos para exportar");
        return;
    }

    const headers = Object.keys(data[0]).join(",");

    const rows = data.map(row =>
        Object.values(row)
            .map(v => `"${v ?? ""}"`)
            .join(",")
    );

    const csvContent = [headers, ...rows].join("\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "reporte.csv";

    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
}

//******************************************
// FUNCION PARA INICIAR EL SISTEMA COMPLETO
//******************************************
async function iniciarSistema() {

    //cargar datos iniciales
    await Promise.all([
        cargarRatingShareCanales(),
        cargarDispositivos(),
        datosGlobalesTv(),
        obtenerGeneroCanal(),
        obtenerEmocionesCanal(),
        obtenerEdadesCanal(),
        obtenerProgramacionCanal()
    ]);

    await cargarHistorial();
    //activar realtime
    realtimeCanales();
    realtimeDispositivos();
    realtimeGlobales();
    realTimeobtenerGeneroCanal();
    realTimeobtenerEmocionesCanal();
    realTimeobtenerEdadesCanal();
    realTimeobtenerProgramasCanal();

    //primer render UI
    window.onBackendUpdate();
}

// arrancar sistema
iniciarSistema();