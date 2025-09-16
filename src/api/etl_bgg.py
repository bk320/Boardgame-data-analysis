# Script ETL coordinador para obtener TODOS los juegos de BoardGameGeek
import pandas as pd
import time
from pathlib import Path
from api_bgg_v1 import obtener_juegos_por_batches

# Carpeta y archivo maestro
carpeta_datos = Path("data/raw/boardgamegeek")
archivo_csv = carpeta_datos / "boardgames.csv"

# Archivo checkpoint para reanudar rápidamente
checkpoint_file = carpeta_datos / "last_processed_id.txt"


def obtener_ids_existentes():
    try:
        df = pd.read_csv(archivo_csv)
        return set(df["id_juego"].astype(str))
    except FileNotFoundError:
        return set()

def leer_checkpoint():
    try:
        if checkpoint_file.exists():
            return int(checkpoint_file.read_text().strip())
    except Exception:
        pass
    return 0


def guardar_checkpoint(last_id):
    try:
        checkpoint_file.write_text(str(int(last_id)))
    except Exception as e:
        print(f"No se pudo escribir checkpoint: {e}")


def generar_ids_faltantes(max_id=500000):

    # Usar checkpoint para evitar leer el CSV completo cada vez
    start_id = leer_checkpoint() + 1
    if start_id == 1:
        ids_existentes = obtener_ids_existentes()
        todos_ids = set(str(i) for i in range(1, max_id + 1))
        faltantes = list(todos_ids - ids_existentes)
        faltantes = sorted(map(int, faltantes))
        return faltantes

    # Si hay checkpoint, generamos IDs de manera secuencial desde el siguiente ID
    if start_id > max_id:
        return []
    return list(range(start_id, max_id + 1))


def ejecutar_ingesta(max_id=500000, batch_size=100, sleep_time=30, max_run_hours=None):

    ids_faltantes = generar_ids_faltantes(max_id)
    print(f"IDs faltantes por procesar: {len(ids_faltantes)} (comenzando en {ids_faltantes[0] if ids_faltantes else 'N/A'})")

    start_time = time.time()
    max_run_seconds = None if max_run_hours is None else float(max_run_hours) * 3600.0

    for i in range(0, len(ids_faltantes), batch_size):
        # Comprobar tiempo límite antes de procesar el siguiente bloque
        if max_run_seconds is not None and (time.time() - start_time) >= max_run_seconds:
            print("Tiempo máximo de ejecución alcanzado. Deteniendo para poder reanudar después.")
            break

        bloque = ids_faltantes[i:i+batch_size]
        print(f"\nProcesando bloque {i//batch_size + 1} con {len(bloque)} IDs... (IDs {bloque[0]}..{bloque[-1]})")

        # Llamada a la función que procesa sub-batches y retorna los últimos IDs procesados
        processed_ids = obtener_juegos_por_batches(bloque, batch_size=10, sleep_time=5)

        # Guardar checkpoint tras cada sub-batch procesado
        for last_id in processed_ids:
            try:
                guardar_checkpoint(last_id)
            except Exception:
                pass

        elapsed = time.time() - start_time
        if max_run_seconds is not None:
            remaining = max_run_seconds - elapsed
            if remaining <= 0:
                print("Tiempo alcanzado tras procesar este bloque.")
                break
            else:
                print(f"Tiempo transcurrido: {round(elapsed,1)}s. Tiempo restante aproximado: {round(remaining,1)}s.")

        # Esperar antes del siguiente bloque
        print(f"Esperando {sleep_time} segundos antes del siguiente bloque...")
        time.sleep(sleep_time)

    print("Ejecución finalizada. Para reanudar, ejecuta el script de nuevo; el checkpoint se encuentra en last_processed_id.txt")


if __name__ == "__main__":
    ejecutar_ingesta(max_id=500000, batch_size=100, sleep_time=60, max_run_hours=12)


