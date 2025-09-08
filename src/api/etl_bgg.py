# Script ETL coordinador para obtener TODOS los juegos de BoardGameGeek
import pandas as pd
import time
from pathlib import Path

# Importamos la función que ya tienes en api_bgg.py
from api_bgg_v1 import obtener_juegos_por_batches

# Carpeta y archivo maestro
carpeta_datos = Path("data/raw/boardgamegeek")
archivo_csv = carpeta_datos / "boardgames.csv"

def obtener_ids_existentes():
    try:
        df = pd.read_csv(archivo_csv)
        return set(df["id_juego"].astype(str))
    except FileNotFoundError:
        return set()

def generar_ids_faltantes(max_id=400000):

    ids_existentes = obtener_ids_existentes()
    todos_ids = set(str(i) for i in range(1, max_id + 1))
    faltantes = list(todos_ids - ids_existentes)
    faltantes = sorted(map(int, faltantes))  
    return faltantes

def ejecutar_ingesta(max_id=400000, batch_size=100, sleep_time=300):

    ids_faltantes = generar_ids_faltantes(max_id)
    print(f"IDs faltantes por procesar: {len(ids_faltantes)}")

    for i in range(0, len(ids_faltantes), batch_size):
        bloque = ids_faltantes[i:i+batch_size]
        print(f"\nProcesando bloque {i//batch_size + 1} con {len(bloque)} IDs...")
        
        obtener_juegos_por_batches(bloque, batch_size=10, sleep_time=5)
        
        print(f"Esperando {sleep_time} segundos antes del siguiente bloque...")
        time.sleep(sleep_time)

if __name__ == "__main__":

    ejecutar_ingesta(max_id=102, batch_size=100, sleep_time=60)


