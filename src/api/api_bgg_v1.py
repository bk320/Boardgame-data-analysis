# Script para obtener datos de juegos de BoardGameGeek
import requests
import xml.etree.ElementTree as ET
import pandas as pd
from pathlib import Path
import time

# Archivo Salida
carpeta_datos = Path("data/raw/boardgamegeek")
carpeta_datos.mkdir(parents=True, exist_ok=True)
archivo_csv = carpeta_datos / "boardgames.csv"

def query_bgg_api(ids_juegos):
    ids_str = ",".join(map(str, ids_juegos))
    url = f'https://www.boardgamegeek.com/xmlapi2/thing?id={ids_str}&stats=1'
    respuesta = requests.get(url)
    if respuesta.status_code != 200:
        print(f"Error al obtener datos del juego ID: {ids_str}")
        return []
    root = ET.fromstring(respuesta.content)
    juegos = []

    for item in root.findall('item'):
        datos = {
            "id_juego": item.get('id'),
            "nombre": item.find("name[@type='primary']").get("value") 
            if item.find("name[@type='primary']") is not None else None,
            "anio_publicacion": item.find("yearpublished").get("value") 
            if item.find("yearpublished") is not None else "N/A",
            "min_jugadores": item.find("minplayers").get("value") 
            if item.find("minplayers") is not None else None,
            "max_jugadores": item.find("maxplayers").get("value") 
            if item.find("maxplayers") is not None else None,
            "duracion": item.find("playingtime").get("value") 
            if item.find("playingtime") is not None else None,
            # Campos adicionales solicitados
            "designers": [l.get("value") for l in item.findall("link[@type='boardgamedesigner']")],
            "publishers": [l.get("value") for l in item.findall("link[@type='boardgamepublisher']")],
            "categories": [l.get("value") for l in item.findall("link[@type='boardgamecategory']")],
            "mecanicas": [l.get("value") for l in item.findall("link[@type='boardgamemechanic']")],
            "promedio_calificacion": item.find('statistics/ratings/average').get('value') if item.find('statistics/ratings/average') is not None else None,
            "numero_de_votos": item.find('statistics/ratings/usersrated').get('value') if item.find('statistics/ratings/usersrated') is not None else None, # esto es el número de votos de usuarios 
            "escala_de_peso": item.find('statistics/ratings/averageweight').get('value') if item.find('statistics/ratings/averageweight') is not None else None, 
            "tiempo_de_juego": item.find("playingtime").get("value")
        }
        juegos.append(datos)
    return juegos

def obtener_juegos_por_batches(ids_juegos, batch_size=10, sleep_time=10):
    juegos_datos = []
    for i in range(0, len(ids_juegos), batch_size):
        lote = ids_juegos[i:i+batch_size]
        print(f"Consultando IDs {lote}")
        datos = query_bgg_api(lote)
        juegos_datos.extend(datos)
        time.sleep(sleep_time)
    if juegos_datos:
        try:
            df_existente = pd.read_csv(archivo_csv)
        except FileNotFoundError:
            df_existente = pd.DataFrame()

        df_nuevo = pd.DataFrame(juegos_datos)
        df_final = pd.concat([df_existente, df_nuevo], ignore_index=True)

        df_final.to_csv(archivo_csv, index=False, encoding="utf-8")
        print(f"\nGuardados {len(df_nuevo)} juegos. Total en archivo: {len(df_final)}")
    else:
        print("\nNo se obtuvieron datos.")

if __name__ == "__main__":
    ids_prueba = [1, 2, 3, 4, 5, 6]
    obtener_juegos_por_batches(ids_prueba, batch_size=10, sleep_time=5)