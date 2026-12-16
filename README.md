# sistema_monitoreo_audiencia_tv

Sistema de monitoreo y análisis de audiencia televisiva que integra procesamiento de señales de audio, visión por computadora, mensajería distribuida y almacenamiento de datos para obtener información sobre el comportamiento de la audiencia frente a contenidos televisivos.

## Descripción del proyecto

Este proyecto implementa un sistema distribuido capaz de analizar información capturada en un entorno de monitoreo televisivo mediante dos flujos de procesamiento independientes:

- **Análisis de audio:** identificación del canal y programa televisivo mediante huellas digitales de audio (*audio fingerprinting*).
- **Análisis de imágenes:** detección de rostros y estimación de características demográficas y emocionales mediante modelos de inteligencia artificial.

Los resultados de ambos procesos son integrados en un backend que calcula métricas de audiencia y permite visualizar la información mediante una interfaz web.

## Arquitectura del sistema

El sistema está organizado en módulos que trabajan de manera independiente y se comunican mediante una arquitectura basada en mensajería distribuida.

### Flujo de procesamiento de audio

1. Recepción y almacenamiento de grabaciones de audio.
2. Publicación de metadatos en Apache Kafka.
3. Extracción de características mediante la Transformada de Fourier de Tiempo Corto (STFT).
4. Detección de picos espectrales y generación de fingerprints.
5. Generación de hashes mediante BLAKE2s.
6. Búsqueda de coincidencias en Redis.
7. Identificación del canal y consulta de la programación televisiva en PostgreSQL.
8. Envío de resultados al backend.

### Flujo de procesamiento de imágenes

1. Recepción y almacenamiento de imágenes.
2. Publicación de metadatos en Apache Kafka.
3. Detección de rostros mediante SCRFD.
4. Clasificación de expresiones faciales mediante Vision Transformer (ViT).
5. Estimación de edad y género mediante ResNet34.
6. Envío de resultados al backend.

### Integración y análisis de datos

El backend, desarrollado con FastAPI, recibe los resultados de ambos flujos mediante WebSockets.

Posteriormente, integra la información por dispositivo y calcula métricas relacionadas con la audiencia, los canales televisivos y los programas.

Los datos y métricas se almacenan en PostgreSQL mediante Supabase y se presentan a través de una interfaz web desarrollada con HTML, CSS y JavaScript.

## Tecnologías utilizadas

| Tecnología | Aplicación |
|---|---|
| Python | Desarrollo de los módulos de procesamiento |
| ESP32 | Captura de información |
| Raspberry Pi | Recepción y procesamiento distribuido |
| Apache Kafka | Comunicación entre procesos mediante tópicos |
| Redis | Búsqueda de fingerprints |
| PostgreSQL / Supabase | Almacenamiento de información y métricas |
| FastAPI | Backend y comunicación mediante WebSockets |
| OpenCV / InsightFace | Procesamiento y detección facial |
| Vision Transformer | Clasificación de expresiones faciales |
| ResNet34 | Estimación de edad y género |
| Librosa | Procesamiento digital de audio |
| HTML, CSS y JavaScript | Interfaz web |
| Docker | Despliegue y gestión de servicios |

## Componentes principales

- **Recepción de datos:** obtiene las imágenes y grabaciones de audio provenientes de los dispositivos de captura.
- **Procesamiento de audio:** genera fingerprints, calcula hashes e identifica coincidencias con canales de referencia.
- **Procesamiento de imágenes:** realiza detección facial y análisis mediante modelos de inteligencia artificial.
- **Backend:** integra los resultados y calcula las métricas de audiencia.
- **Base de datos:** almacena la información estructurada y los resultados del análisis.
- **Frontend:** presenta los resultados mediante una interfaz web.

## Métricas del sistema

El sistema contempla el cálculo y seguimiento de indicadores como:

- Audiencia actual.
- Rating.
- Share.
- Cantidad de dispositivos activos.
- Distribución de audiencia por canal.
- Características demográficas estimadas.
- Distribución de expresiones faciales.
- Historial y evolución de las métricas.
- Estadísticas asociadas a los programas televisivos.

## Estructura del proyecto

La estructura definitiva del repositorio se documentará de acuerdo con los módulos y directorios incluidos en el código fuente.

## Instalación y ejecución

Las instrucciones de instalación, configuración de servicios, variables de entorno y ejecución se incorporarán según la configuración real del proyecto.

## Consideraciones

- Los resultados de edad, género y expresiones faciales son estimaciones generadas por modelos de inteligencia artificial.
- El sistema requiere configurar los servicios de mensajería, almacenamiento y base de datos.
- Las rutas de almacenamiento de archivos deben ser accesibles para los procesos que los consumen.

## Autora

Desarrollado como proyecto de grado de Ingeniería Electrónica.

**Área:** Sistemas inteligentes, procesamiento digital de señales, inteligencia artificial y sistemas distribuidos.

