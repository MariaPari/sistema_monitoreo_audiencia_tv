    function cargar_contenido_dispositivos(){ 
        renderizarTabla();
        actualizarMetricas();
        if (window.estado.dispositivos_estudio.length > 0) {
            idDispositivoSeleccionado =
                window.estado.dispositivos_estudio[0].id;

            seleccionarDispositivo(idDispositivoSeleccionado);
        }
    }

    let idDispositivoSeleccionado = null;

    // Renderizado de tabla
    function renderizarTabla() {
      const cuerpoTabla = document.getElementById("cuerpoTabla");
      cuerpoTabla.innerHTML = "";

      window.estado.dispositivos_estudio.forEach(dispositivo => {
        const fila = document.createElement("tr");
        if (dispositivo.id === idDispositivoSeleccionado) fila.classList.add("fila-seleccionada");

        let claseEtiqueta = "etiqueta-exito";
        let iconoEstado = "fa-circle-check";

        if (dispositivo.estado === "Fuera de Línea") { 
          claseEtiqueta = "etiqueta-secundaria"; 
          iconoEstado = "fa-power-off"; 
        } else if (dispositivo.estado === "Falla") { 
          claseEtiqueta = "etiqueta-peligro"; 
          iconoEstado = "fa-triangle-exclamation"; 
        }

        fila.innerHTML = `
          <td class="texto-azul" style="font-weight:700;">${dispositivo.id}</td>
          <td>${dispositivo.direccion}</td>
          <td>${dispositivo.responsable}</td>
          <td><span class="etiqueta-estado ${claseEtiqueta}"><i class="fa-solid ${iconoEstado}"></i> ${dispositivo.estado}</span></td>
          <td style="text-align: center;">
            <button class="boton boton-secundario" style="padding: 0.3rem 0.6rem;" title="Ver Detalle" onclick="seleccionarDispositivo('${dispositivo.id}')">
              <i class="fa-solid fa-eye"></i>
            </button>
          </td>
        `;

        fila.addEventListener("click", () => seleccionarDispositivo(dispositivo.id));
        cuerpoTabla.appendChild(fila);
      });
    }

    // Seleccionar dispositivo y llenar datos de detalle
    function seleccionarDispositivo(id) {
      idDispositivoSeleccionado = id;
      const dispositivo = window.estado.dispositivos_estudio.find(d => d.id === id);
      if (!dispositivo) return;

      document.querySelectorAll("#cuerpoTabla tr").forEach(fila => {
        fila.classList.remove("fila-seleccionada");
        if (fila.cells[0] && fila.cells[0].innerText === id) {
          fila.classList.add("fila-seleccionada");
        }
      });

      document.getElementById("detalleId").innerText = dispositivo.id;
      document.getElementById("detalleFecha").innerText = dispositivo.fechaInstalacion;
      document.getElementById("detalleDireccion").innerText = dispositivo.direccion;
      document.getElementById("detalleLatitud").innerText = dispositivo.latitud;
      document.getElementById("detalleLongitud").innerText = dispositivo.longitud;
      document.getElementById("detalleResponsable").innerText = dispositivo.responsable;
      document.getElementById("detalleTelefono").innerText = dispositivo.telefono;

      const estadoGeneral = (dispositivo.camara === "Correcto" && dispositivo.microfono === "Correcto")? "Correcto": "Error";
      document.getElementById("etiquetaEstadoGeneral").innerHTML = obtenerHtmlEtiqueta(estadoGeneral);

      document.getElementById("etiquetaEstadoCamara").innerHTML = obtenerHtmlEtiqueta(dispositivo.camara, "camara");
      document.getElementById("etiquetaEstadoMicrofono").innerHTML = obtenerHtmlEtiqueta(dispositivo.microfono, "microfono");
    }

    // Generador de badges en CSS puro
    function obtenerHtmlEtiqueta(estado, tipoComponente = "circulo") {
        let icono =
            tipoComponente === "camara"
                ? "fa-video"
                : tipoComponente === "microfono"
                ? "fa-microphone"
                : "fa-circle";

        if (estado === "Correcto") {

            return `
                <span class="etiqueta-estado etiqueta-exito">
                    <i class="fa-solid ${icono}"></i>
                    Correcto
                </span>
            `;

        } else if (estado === "Advertencia") {

            return `
                <span class="etiqueta-estado etiqueta-advertencia">
                    <i class="fa-solid fa-triangle-exclamation"></i>
                    Advertencia
                </span>
            `;

        } else {

            return `
                <span class="etiqueta-estado etiqueta-peligro">
                    <i class="fa-solid fa-triangle-exclamation"></i>
                    Error
                </span>
            `;
        }
    }

    // Actualizacion de contadores
    function actualizarMetricas() {
      document.getElementById("contadorTotal").innerText = window.estado.dispositivos_estudio.length;
      document.getElementById("contadorEnLinea").innerText = window.estado.dispositivos_estudio.filter(d => d.estado === "En Línea").length;
      document.getElementById("contadorFueraDeLinea").innerText = window.estado.dispositivos_estudio.filter(d => d.estado === "Fuera de Línea").length;
      document.getElementById("contadorFallas").innerText = window.estado.dispositivos_estudio.filter(d => !(d.camara === "Correcto" && d.microfono === "Correcto")).length;
    }

    // Procesar Formulario de Registro
    document.getElementById("formularioRegistrar").addEventListener("submit", async (evento) => {
      evento.preventDefault();
      
      const nuevoDispositivo = {

        dispositivo_tv: document.getElementById("registroId").value,
        fecha_instalacion: document.getElementById("registroFecha").value,
        direccion: document.getElementById("registroDireccion").value,
        latitud: parseFloat(document.getElementById("registroLatitud").value),
        longitud: parseFloat(document.getElementById("registroLongitud").value),
        nombre_responsable: document.getElementById("registroResponsable").value,
        celular_responsable: document.getElementById("registroTelefono").value,

        estado_tv: false,
        estado_sensores: 3
      };

      const { error } = await supabaseClient
        .from("dispositivos_tv_estudio")
        .insert([nuevoDispositivo]);

      if (error) {
        console.error(error);
        alert("Error al registrar el dispositivo");
        return;
      }

      await cargarDispositivos();

      renderizarTabla();
      actualizarMetricas();
      seleccionarDispositivo(nuevoDispositivo.id);

      cerrarModal("modalRegistrar");
      document.getElementById("formularioRegistrar").reset();
    });

    // Control de Modales nativo
    function abrirModal(idModal) {
      document.getElementById(idModal).classList.add("activo");
    }

    function cerrarModal(idModal) {
      document.getElementById(idModal).classList.remove("activo");
    }

    function confirmarEliminacion() {
      if (!idDispositivoSeleccionado) return;
      document.getElementById("idDispositivoEliminar").innerText = idDispositivoSeleccionado;
      abrirModal("modalEliminar");
    }

    async function ejecutarEliminacion() {

      const { error } = await supabaseClient
        .from("dispositivos_tv_estudio")
        .delete()
        .eq("dispositivo_tv", idDispositivoSeleccionado);

      if (error) {
        console.error(error);
        alert("Error al eliminar el dispositivo");
        return;
      }

      // Recargar los datos desde Supabase
      await cargarDispositivos();

      renderizarTabla();
      actualizarMetricas();

      if (window.estado.dispositivos_estudio.length > 0) {
        seleccionarDispositivo(window.estado.dispositivos_estudio[0].id);
      }

      cerrarModal("modalEliminar");
    }