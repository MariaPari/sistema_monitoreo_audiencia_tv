
import os
import time
import subprocess

from kafka.admin import KafkaAdminClient


# ==========================================
# CONFIGURACION
# ==========================================

KAFKA_SERVIDOR = os.getenv(
    "KAFKA_BOOTSTRAP_SERVERS",
    "kafka:9092"
)

CONFIG_SUPERVISOR = "/etc/supervisor/conf.d/supervisord.conf"

INTERVALO_COMPROBACION = 10

FALLOS_MAXIMOS = 3

EXITOS_MAXIMOS = 3


# ==========================================
# COMPROBAR SI KAFKA RESPONDE
# ==========================================

def kafka_disponible():

    admin = None

    try:

        admin = KafkaAdminClient(
            bootstrap_servers=KAFKA_SERVIDOR,
            client_id="monitor_receptor",
            request_timeout_ms=5000
        )

        # Solicitar la lista de topicos a Kafka
        admin.list_topics()

        return True

    except Exception as e:

        print(
            f"[MONITOR] Kafka no responde: {e}",
            flush=True
        )

        return False

    finally:

        if admin is not None:

            try:
                admin.close()
            except Exception:
                pass


# ==========================================
# CONTROLAR SUPERVISOR
# ==========================================

def controlar_workers(accion):

    comando = [
        "supervisorctl",
        "-c",
        CONFIG_SUPERVISOR,
        accion,
        "audio",
        "imagenes"
    ]

    try:

        resultado = subprocess.run(
            comando,
            capture_output=True,
            text=True,
            timeout=40
        )

        print(
            f"[MONITOR] Supervisor ({accion}): "
            f"{resultado.stdout} {resultado.stderr}",
            flush=True
        )

        return resultado.returncode == 0

    except Exception as e:

        print(
            f"[MONITOR] Error controlando workers: {e}",
            flush=True
        )

        return False


# ==========================================
# PROGRAMA PRINCIPAL
# ==========================================

def monitorizar():

    print(
        "[MONITOR] Monitor de Kafka iniciado",
        flush=True
    )

    fallos = 0

    while True:

        if kafka_disponible():

            fallos = 0

            time.sleep(INTERVALO_COMPROBACION)

            continue

        fallos += 1

        print(
            f"[MONITOR] Fallo {fallos}/{FALLOS_MAXIMOS}",
            flush=True
        )

        if fallos < FALLOS_MAXIMOS:

            time.sleep(INTERVALO_COMPROBACION)

            continue

        # ==================================
        # KAFKA NO RESPONDE
        # ==================================

        print(
            "[MONITOR] Kafka no esta disponible. "
            "Deteniendo ambos workers...",
            flush=True
        )

        controlar_workers("stop")

        # ==================================
        # ESPERAR RECUPERACION
        # ==================================

        print(
            "[MONITOR] Esperando recuperacion de Kafka...",
            flush=True
        )

        exitos = 0

        while exitos < EXITOS_MAXIMOS:

            if kafka_disponible():

                exitos += 1

                print(
                    f"[MONITOR] Kafka disponible "
                    f"({exitos}/{EXITOS_MAXIMOS})",
                    flush=True
                )

            else:

                exitos = 0

            if exitos < EXITOS_MAXIMOS:

                time.sleep(5)

        # ==================================
        # REINICIAR WORKERS
        # ==================================

        print(
            "[MONITOR] Kafka recuperado. "
            "Iniciando nuevamente los workers...",
            flush=True
        )

        controlar_workers("start")

        fallos = 0

        time.sleep(INTERVALO_COMPROBACION)


if __name__ == "__main__":

    monitorizar()
