# Script para obtener datos de juegos de BoardGameGeek
import requests
import xml.etree.ElementTree as ET
import pandas as pd
from pathlib import Path

# Creación de la carpeta contenedora
carpeta_datos = Path("data/raw/boardgamegeek")
carpeta_datos.mkdir(parents=True, exist_ok=True)
archivo_csv = carpeta_datos / "boardgames.csv"

def query_bgg_api(id_juego):
    url = f'https://www.boardgamegeek.com/xmlapi2/thing?id={id_juego}&stats=1'
    respuesta = requests.get(url)
    if respuesta.status_code != 200:
        print(f"Error al obtener datos del juego ID: {id_juego}")
        return None
    root = ET.fromstring(respuesta.content)
    item = root.find('item')

    if item is None:
        print(f"No se encontró información para el juego ID: {id_juego}")
        return None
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
    return datos
if __name__ == "__main__":
    ids_juegos = [822, 174430, 68448]

    juegos_datos = []
    for game_id in ids_juegos:
        datos = query_bgg_api(game_id)
        if datos:
            juegos_datos.append(datos)
            
    if juegos_datos:
        try:
            df_existente = pd.read_csv(archivo_csv)
        except FileNotFoundError:
            df_existente = pd.DataFrame()

        df_nuevo = pd.DataFrame(juegos_datos)

        df_final = pd.concat([df_existente, df_nuevo], ignore_index=True)
        df_final = df_final.drop_duplicates(subset="id_juego")

        df_final.to_csv(archivo_csv, index=False, encoding="utf-8")
        print(f"Guardados {len(df_nuevo)} juegos. Total en archivo: {len(df_final)}")