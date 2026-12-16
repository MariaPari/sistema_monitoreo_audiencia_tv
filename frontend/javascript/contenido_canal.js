let grafica_audiencia_tiempo = null;
let chartInstancesGlobal = {};
let internalCards = [];

function cargar_contenido_canal(canal) {
    //--> titulo del canal seleccionado 
    document.getElementById("canal_tv_actual").innerText = canales[canal].nombre;

    //--> logos correspondientes al canal seleccionado 
    document.querySelector(".estilo_logo_canal_contenido").src = `imagenes/${canal}.png`;
    document.querySelector(".canal-logo").src = `imagenes/${canal}.png`;

    //--> metricas globales del canal de tv seleccionado
    document.getElementById("rating_actual").innerText = window.estado.rating_canales[canal] ?? 0;
    document.getElementById("share_actual").innerText = (window.estado.share_canales[canal] ?? 0) + "%";
    document.getElementById("audiencia_actual").innerText = window.estado.audiencia_actual_por_canal[canal] ?? 0;
    document.getElementById("picoAudiencia").innerText = window.estado.pico_audiencia_por_canal[canal] ?? 0;
    document.getElementById("horaEvento").innerText = window.estado.hora_pico_audiencia_canal[canal] ?? "--";
    document.getElementById("crecAudiencia").innerText = (window.estado.tasa_crecimiento_audiencia_canal[canal] ?? 0) + "%";
    document.getElementById("audienciaPromGlobal").innerText = Math.round(Number(window.estado.promedio_ponderado_audiencia_canal[canal] ?? 0));

    iniciar_dashboard(canal); 
}

function iniciar_dashboard(canal){
        // DESTRUIR grafica lineal 
        if (grafica_audiencia_tiempo) {
            grafica_audiencia_tiempo.destroy();
            grafica_audiencia_tiempo = null;
        }

        // DESTRUIR graficas circulares
        Object.values(chartInstancesGlobal).forEach(chart => {
            if (chart) chart.destroy();
        });

        chartInstancesGlobal = {};

        // LIMPIAR HTML
        document.getElementById('hora_linea_tiempo').innerHTML = '';
        document.getElementById('contenedor_programa').innerHTML = '';

        // LIMPIAR arrays
        internalCards = [];

        // LIMPIAR PANEL HISTORICO
        document.getElementById('nombrePrograma').innerText = "--";
        document.getElementById('tipoProgramaBadge').innerText = "--";
        document.getElementById('audienciaProm').innerText = "--";

        document.getElementById('generoDominantePrograma').innerText = "--";
        document.getElementById('emocionDominantePrograma').innerText = "--";
        document.getElementById('publicoDominantePrograma').innerText = "--";

        // OCULTAR PANEL
        document.getElementById('bloque_metricas_seleccionado')
            .classList.add('ocultar-bloque');

       
        let programaSeleccionado = null;
        const PX_POR_MINUTO = 5;
        const ancho_columna_canal = 80;
        let ultimaAudienciaGuardada = {};
        let timelineZeroDate = new Date();
        timelineZeroDate.setHours(0, 0, 0, 0); 

        const hoyStr = new Date().toISOString().split("T")[0];
        
        const DEFAULT_PROG_COLOR = "rgba(30, 41, 59, 0.85)"; 
        const LIVE_PROG_COLOR = "rgba(2, 132, 199, 0.9)";     

        const configuracionCirculos = {
            generos: {etiquetas: ['Mujeres', 'Hombres'], colores: ['#ff4fa3', '#00c6ff']},
            emociones: {etiquetas: ['Feliz', 'Triste', 'Neutral', 'Enojado', 'Miedo', 'Sorpresa', 'Asco'],
                       colores: ['#facc15', '#3b82f6', '#94a3b8', '#ef4444', '#7c3aed', '#06b6d4', '#22c55e']},
            edades: {etiquetas: ['Infantil', 'Adolescente', 'Adulto joven', 'Adulto', 'Adulto mayor'],
                       colores: ['#ffb703', '#00b4d8', '#8338ec', '#ef476f', '#2a9d8f']}
        }

        let cambio_slider = 0;
        let eje24HorasLabels = [];
        let datos24HorasAudiencia = [];

        function formatoHora(date) {
            let h = date.getHours();
            let m = String(date.getMinutes()).padStart(2, '0');
            let ampm = h >= 12 ? 'PM' : 'AM';
            h = h % 12 || 12;
            return `${h}:${m} ${ampm}`;
        }

        async function construir_dashboard_canal() {
            const diasSemana = [
                "DOMINGO",
                "LUNES",
                "MARTES",
                "MIÉRCOLES",
                "JUEVES",
                "VIERNES",
                "SÁBADO"
            ];

            const dia_hoy = new Date();
            const nombreDia = diasSemana[dia_hoy.getDay()];
            document.getElementById('todayDay').innerText = nombreDia;

            const hora_linea_tiempo = document.getElementById('hora_linea_tiempo');
            let horaInicial = new Date(timelineZeroDate.getTime());
            
            for (let i = 0; i <= 48; i++) {
                const mark = document.createElement('div');
                mark.className = 'time-mark';
                mark.innerText = formatoHora(horaInicial);
                mark.style.width = `${30 * PX_POR_MINUTO}px`; 
                mark.style.display = 'inline-block';
                hora_linea_tiempo.appendChild(mark);
                horaInicial = new Date(horaInicial.getTime() + 30 * 60 * 1000);
            }

            const track = document.getElementById('contenedor_programa');

            const programacionCanal = window.estado.programacion_por_canal[canal];
            if (!programacionCanal?.programas) {
                document.getElementById('nombre-programa-emitido').innerText = "--";
                document.getElementById('metaAudienceType').innerText = "--";
                document.getElementById('contenedor_lista_horarios').innerHTML = '';
                return;
            }
            programacionCanal.programas.forEach(prog => {
                const card = document.createElement('div');
                card.className = 'program-card';
                card.setAttribute('id', `card_${prog.id}`);
                
                const duracionMinutos = (prog.end - prog.start) / 60000;
                const posicionMinutosInicio = (prog.start - timelineZeroDate.getTime()) / 60000;

                card.style.width = `${duracionMinutos * PX_POR_MINUTO}px`;
                card.style.left = `${posicionMinutosInicio * PX_POR_MINUTO}px`;
                card.style.backgroundColor = DEFAULT_PROG_COLOR;
                card.style.border = "1px solid rgba(255,255,255,0.08)";

                card.innerHTML = `
                    <div style="padding: 8px 10px;">
                        <div class="program-title" style="font-weight:bold; color:#fff; font-size:13px; white-space: nowrap; text-overflow: ellipsis; overflow: hidden;">${prog.title}</div>
                        <div class="program-time" style="font-size:11px; color:#cbd5e1; margin-top:2px;">${formatoHora(new Date(prog.start))} - ${formatoHora(new Date(prog.end))}</div>
                    </div>
                `;

                card.addEventListener('click', () => {
                    evaluarSeleccionPrograma(prog);
                });

                track.appendChild(card);

                internalCards.push({
                    id: prog.id, element: card, start: prog.start, end: prog.end, dataRef: prog
                });
            });

            // <-- PRUEBA PARA VER SI TODOS LOS CANALES SE ESTAN MOSTRANDO
            //console.log("===== INFORMACIÓN DEL CONTENEDOR =====");
            //console.log("offsetWidth:", track.offsetWidth);
            //console.log("scrollWidth:", track.scrollWidth);
            //console.log("children:", track.children.length);

            //Array.from(track.children).forEach((card, i) => {
            //    console.log(
            //        i,
            //        card.style.left,
            //        card.style.width,
            //        card.textContent.trim()
            //    );
            //});

            const scroller = document.getElementById('timeScroller');
            scroller.addEventListener('input', (e) => {
                cambio_slider = parseInt(e.target.value);
                actualizar_posicion_manual_epg();
            });

            await construirVectoresGraficaTiempo();
            iniciar_graficas();
            procesarCambiosTiempoReal();
            actualizar_posicion_manual_epg();
        }

        async function construirVectoresGraficaTiempo() {
            const historial = await cargarHistorialAudiencia(canal);

            eje24HorasLabels = [];
            datos24HorasAudiencia = [];

            historial.forEach(item => {
                const fecha = new Date(item.hora);

                const hora = fecha.toLocaleTimeString("es-BO", {
                    hour: "2-digit",
                    minute: "2-digit"
                });

                eje24HorasLabels.push(hora);
                datos24HorasAudiencia.push(item.audiencia);
            });
        }

        async function procesarCambiosTiempoReal() {
            const ahora = new Date();
            const realTimestamp = ahora.getTime();

            const audienciaActual = window.estado.audiencia_actual_por_canal[canal] ?? 0;
            // guardar SOLO si cambio 
            if (ultimaAudienciaGuardada[canal] !== audienciaActual) {
                ultimaAudienciaGuardada[canal] = audienciaActual;
                await guardarHistorialAudiencia(canal, audienciaActual);
            }

            await construirVectoresGraficaTiempo();

            if (grafica_audiencia_tiempo) {
                grafica_audiencia_tiempo.data.labels = eje24HorasLabels;
                grafica_audiencia_tiempo.data.datasets[0].data = datos24HorasAudiencia;
                grafica_audiencia_tiempo.update('none');
            }

            let enEmisionReal = null;
            internalCards.forEach(item => {
                if (realTimestamp >= item.start && realTimestamp <= item.end) {
                    item.element.style.backgroundColor = LIVE_PROG_COLOR;
                    enEmisionReal = item.dataRef;
                } else {
                    item.element.style.backgroundColor = DEFAULT_PROG_COLOR;
                }
            });

            if(enEmisionReal) {
                document.getElementById('nombre-programa-emitido').innerText = enEmisionReal.title;
                document.getElementById('metaAudienceType').innerText = enEmisionReal.tipo;

                const contenedorHorarios = document.getElementById('contenedor_lista_horarios');

                contenedorHorarios.innerHTML = '';

                if(enEmisionReal.horariosEmision) {
                    enEmisionReal.horariosEmision.forEach(hStr => {
                        const bloque = document.createElement('div');
                        bloque.className = 'bloque-horario-individual';
                        bloque.innerText = hStr;
                        contenedorHorarios.appendChild(bloque);
                    });
                }
                actualizarGraficosCirculares();
            }
        }

        function actualizar_posicion_manual_epg() {
            const hora_actual = new Date();
            let hora_visualizar = new Date(hora_actual.getTime() + (cambio_slider * 60 * 1000));

            const centerOffset = document.getElementById('contenido_linea_tiempo_wrapper').offsetWidth / 2;
            const minutos_pasados = (hora_visualizar.getTime() - timelineZeroDate.getTime()) / 60000;
            const desplazamientoX = centerOffset - (minutos_pasados * PX_POR_MINUTO);

            document.getElementById('hora_linea_tiempo').style.transform = `translateX(${desplazamientoX}px)`;
            document.getElementById('contenedor_programa').style.transform = `translateX(${desplazamientoX}px)`;

            document.getElementById('linea_vertical').style.transform = `translateX(${centerOffset + ancho_columna_canal}px) `;
            document.getElementById('hora_linea_vertical').innerText = formatoHora(hora_visualizar);
        }

        function evaluarSeleccionPrograma(programa) {
            const ahoraMismo = new Date().getTime();
            const panelMetricas = document.getElementById('bloque_metricas_seleccionado');

            internalCards.forEach(item => item.element.classList.remove('selected-program'));

            if (programa.end < ahoraMismo) {
                programaSeleccionado = programa;
                
                const tarjetaDom = document.getElementById(`card_${programa.id}`);
                if(tarjetaDom) tarjetaDom.classList.add('selected-program');

                document.getElementById('nombrePrograma').innerText = programa.title;
                document.getElementById('tipoProgramaBadge').innerText = `[${programa.tipo}]`;
                document.getElementById('audienciaProm').innerText = programa.promedio;

                document.getElementById('generoDominantePrograma').innerText = programa.generoDominante || "--";
                document.getElementById('emocionDominantePrograma').innerText = programa.emocionDominante || "--";
                document.getElementById('publicoDominantePrograma').innerText = programa.publicoDominante || "--";

                panelMetricas.classList.remove('ocultar-bloque');
            } else {
                programaSeleccionado = null;
                panelMetricas.classList.add('ocultar-bloque');
                
                let timestampActual = new Date().getTime();
                let actual = programacionCanal.programas.find(p => timestampActual >= p.start && timestampActual <= p.end);
                if (actual) actualizarGraficosCirculares();
            }

            if (grafica_audiencia_tiempo) {
                grafica_audiencia_tiempo.update();
            }
        }

        // Aplica fluctuaciones aleatorias directamente sobre los arreglos del programa inyectado
        function actualizarGraficosCirculares() {
            const datosGenero = window.estado.genero_por_canal[canal];
            const datosEmociones = window.estado.emociones_por_canal[canal];
            const datosEdades = window.estado.tipo_audiencia_por_canal[canal];

            // GENERO
            if (chartInstancesGlobal.genderMain) {
                chartInstancesGlobal.genderMain.data.datasets[0].data = datosGenero;
                chartInstancesGlobal.genderMain.update('none');
            }

            // EMOCIONES
            if (chartInstancesGlobal.emotionMain) {
                chartInstancesGlobal.emotionMain.data.datasets[0].data = datosEmociones;
                chartInstancesGlobal.emotionMain.update('none');
            }

            // EDADES
            if (chartInstancesGlobal.peopleMain) {
                chartInstancesGlobal.peopleMain.data.datasets[0].data = datosEdades;
                chartInstancesGlobal.peopleMain.update('none');
            }
        }

        function iniciar_graficas() {
            const doughnutOptions = {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '50%',
                radius: '100%', // Circulos maximizados para usar todo el espacio asignado construir_dashboard_canal()
                plugins: {
                    legend: {
                        display: true,
                        position: 'right',
                        labels: { color: '#cbd5e1', usePointStyle: true, pointStyle: 'circle', padding: 12, font: { size: 11 } }
                    },
                    datalabels: {
                        color: '#ffffff',
                        formatter: (value) => value + '%',
                        font: { size: 16, weight: 'bold' },
                        textStrokeColor: 'rgba(0,0,0,0.5)',
                        textStrokeWidth: 2
                    }
                }
            };

            const verticalBlockHighlightPlugin = {
                id: 'verticalBlockHighlightPlugin',
                beforeDatasetsDraw(chart) {
                    if (!programaSeleccionado) return;

                    const { ctx, chartArea, scales } = chart;
                    const xScale = scales.x;

                    let horaInicioIndex = new Date(programaSeleccionado.start).getHours();
                    let horaFinIndex = new Date(programaSeleccionado.end).getHours();

                    let leftPixel = xScale.getPixelForValue(horaInicioIndex);
                    let rightPixel = xScale.getPixelForValue(horaFinIndex);

                    if(rightPixel < leftPixel || isNaN(rightPixel)) rightPixel = chartArea.right;
                    if(isNaN(leftPixel)) leftPixel = chartArea.left;

                    ctx.save();
                    ctx.fillStyle = 'rgba(250, 204, 21, 0.12)'; 
                    ctx.fillRect(leftPixel, chartArea.top, (rightPixel - leftPixel) || 4, chartArea.bottom - chartArea.top);
                    ctx.restore();
                }
            };

            grafica_audiencia_tiempo = new Chart(document.getElementById('audiencia_tiempo').getContext('2d'), {
                type: 'line',
                data: {
                    labels: eje24HorasLabels,
                    datasets: [{
                        data: datos24HorasAudiencia,
                        borderColor: '#06b6d4',
                        borderWidth: 3,
                        pointBackgroundColor: '#06b6d4',
                        pointRadius: 2,
                        fill: true,
                        backgroundColor: 'rgba(6, 182, 212, 0.05)',
                        tension: 0.3
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false }, datalabels: { display: false } },
                    scales: {
                        x: { grid: { color: 'rgba(255,255,255,0.02)' }, ticks: { color: '#64748b', maxRotation: 45, minRotation: 45, font: { size: 9 } } },
                        y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#64748b' } }
                    }
                },
                plugins: [verticalBlockHighlightPlugin]
            });

            chartInstancesGlobal.genderMain = new Chart(document.getElementById('circulo_genero').getContext('2d'), {
                type: 'doughnut',data: {labels: configuracionCirculos.generos.etiquetas, datasets: [{data: [0, 0],backgroundColor: configuracionCirculos.generos.colores,borderWidth: 2}]},
                options: doughnutOptions,
                plugins: [ChartDataLabels]
            });
    
            chartInstancesGlobal.emotionMain = new Chart(document.getElementById('circulo_emociones').getContext('2d'), {
                type: 'doughnut',data: { labels: configuracionCirculos.emociones.etiquetas, datasets: [{data: [0, 0, 0, 0, 0, 0, 0], backgroundColor: configuracionCirculos.emociones.colores, borderWidth: 2}]},
                options: doughnutOptions,
                plugins: [ChartDataLabels]
            });

            chartInstancesGlobal.peopleMain = new Chart(document.getElementById('circulo_tipo_audiencia').getContext('2d'), {
                type: 'doughnut',data: {labels: configuracionCirculos.edades.etiquetas, datasets: [{data: [0, 0, 0, 0, 0], backgroundColor: configuracionCirculos.edades.colores, borderWidth: 2}]},
                options: doughnutOptions,
                plugins: [ChartDataLabels]
            });
        }

        async function guardarHistorialAudiencia(canal, audiencia) {
            const ahora = new Date();
            const horaLocal = ahora.toLocaleTimeString("es-BO", {
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
                hour12: false
            });

            const fechaLocal = ahora.toLocaleDateString("sv-SE");
            const fechaHoraLocal = `${fechaLocal} ${horaLocal}`;
            const { error } = await supabaseClient
                .from("historial_audiencia_canal")
                .insert({
                    nombre_canal: canal,
                    audiencia: audiencia,
                    hora: fechaHoraLocal
                });

            if (error) {
                console.error(error);
            }
        }

        async function cargarHistorialAudiencia(canal) { 
            const { data, error } = await supabaseClient
                .from("historial_audiencia_canal")
                .select("*")
                .eq("nombre_canal", canal)
                .order("id", { ascending: true });

            if (error) {
                console.error(error);
                return [];
            }

            return data;
        }
        construir_dashboard_canal();
}