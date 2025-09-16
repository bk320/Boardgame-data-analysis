# Script para obtener datos de juegos de BoardGameGeek
import requests
import xml.etree.ElementTree as ET
import pandas as pd
from pathlib import Path
import time
import random
from dotenv import load_dotenv
import os

# Token de autenticación BGG
load_dotenv()
TOKEN_BGG = os.getenv("token_board_game_dip03")

# Archivo Salida
carpeta_datos = Path("data/raw/boardgamegeek")
carpeta_datos.mkdir(parents=True, exist_ok=True)
archivo_csv = carpeta_datos / "boardgames.csv"
failed_ids_file = carpeta_datos / "failed_ids.txt"

def query_bgg_api(ids_juegos, max_retries=6, backoff_factor=2, initial_backoff=1.0):
    headers = {"Authorization": f"Bearer {TOKEN_BGG}"}
    ids_str = ",".join(map(str, ids_juegos))
    url = f'https://www.boardgamegeek.com/xmlapi2/thing?id={ids_str}&stats=1'

    attempt = 0
    while attempt < max_retries:
        respuesta = requests.get(url, headers=headers)
        status = respuesta.status_code
        if status == 200:
            break
        if status == 202 or status == 429 or (500 <= status < 600):
            backoff = initial_backoff * (backoff_factor ** attempt)
            jitter = random.uniform(0, backoff * 0.1)
            sleep_time = backoff + jitter
            print(f"Respuesta {status} para IDs {ids_str}. Reintentando en {round(sleep_time,1)}s (intento {attempt+1}/{max_retries})")
            time.sleep(sleep_time)
            attempt += 1
            continue
        
        print(f"Error al obtener datos del juego ID: {ids_str} - status {status}")
        return []

    if respuesta.status_code != 200:
        print(f"No se pudo obtener datos para IDs {ids_str} después de {max_retries} intentos. status={respuesta.status_code}")
        return []

    root = ET.fromstring(respuesta.content)
    juegos = []

    for item in root.findall('item'):
        lang_level = None
        lang_text = None
        lang_top_votes = 0
        lang_total_votes = 0
        lang_percentage = None

        lang_poll = item.find("poll[@name='language_dependence']")
        if lang_poll is not None:
            for results in lang_poll.findall('results'):
                for result in results.findall('result'):
                    numvotes = result.get('numvotes')
                    try:
                        votos = int(numvotes) if numvotes is not None else 0
                    except Exception:
                        votos = 0
                    lang_total_votes += votos
                    if votos > lang_top_votes:
                        lang_top_votes = votos
                        lang_level = result.get('level')
                        lang_text = result.get('value')
            if lang_total_votes > 0:
                try:
                    lang_percentage = round((lang_top_votes / lang_total_votes) * 100, 2)
                except Exception:
                    lang_percentage = None

        stats = item.find('statistics/ratings')
        def safe_get(el, path):
            if el is None:
                return None
            node = el.find(path)
            return node.get('value') if node is not None else None

        datos = {
            # Identificación básica
            "id_juego": item.get('id'),
            "nombre": item.find("name[@type='primary']").get("value") if item.find("name[@type='primary']") is not None else None,
            "nombres_alternativos": [n.get("value") for n in item.findall("name[@type='alternate']")],
            "thumbnail": item.findtext('thumbnail'),
            "image": item.findtext('image'),
            "descripcion": item.findtext("description"),

            # Información general
            "anio_publicacion": item.find('yearpublished').get('value') if item.find('yearpublished') is not None else None,
            "min_jugadores": item.find('minplayers').get('value') if item.find('minplayers') is not None else None,
            "max_jugadores": item.find('maxplayers').get('value') if item.find('maxplayers') is not None else None,
            "edad_minima": item.find('minage').get('value') if item.find('minage') is not None else None,

            # Duraciones
            "duracion_promedio": item.find('playingtime').get('value') if item.find('playingtime') is not None else None,
            "duracion_minima": item.find('minplaytime').get('value') if item.find('minplaytime') is not None else None,
            "duracion_maxima": item.find('maxplaytime').get('value') if item.find('maxplaytime') is not None else None,

            # Clasificación del juego
            "categorias": [c.get("value") for c in item.findall("link[@type='boardgamecategory']")],
            "mecanicas": [m.get("value") for m in item.findall("link[@type='boardgamemechanic']")],
            "familias": [f.get("value") for f in item.findall("link[@type='boardgamefamily']")],
            "expansiones": [e.get("value") for e in item.findall("link[@type='boardgameexpansion']")],
            "implementaciones": [i.get("value") for i in item.findall("link[@type='boardgameimplementation']")],

            # Autores y editoriales
            "disenadores": [d.get("value") for d in item.findall("link[@type='boardgamedesigner']")],
            "artistas": [a.get("value") for a in item.findall("link[@type='boardgameartist']")],
            "editoriales": [p.get("value") for p in item.findall("link[@type='boardgamepublisher']")],

            # Estadísticas de popularidad
            "numero_votos": safe_get(stats, 'usersrated'),
            "promedio_calificacion": safe_get(stats, 'average'),
            "promedio_bayesiano": safe_get(stats, 'bayesaverage'),
            "desviacion_estandar": safe_get(stats, 'stddev'),
            "mediana": safe_get(stats, 'median'),

            # Comunidad BGG
            "propietarios": safe_get(stats, 'owned'),
            "en_intercambio": safe_get(stats, 'trading'),
            "lo_quieren": safe_get(stats, 'wanting'),
            "en_lista_deseos": safe_get(stats, 'wishing'),

            # Dependencia del idioma (ganador + totales)
            "dependencia_idioma_nivel": lang_level,
            "dependencia_idioma_texto": lang_text,
            "dependencia_idioma_votos_ganador": lang_top_votes,
            "dependencia_idioma_votos_total": lang_total_votes,
            "dependencia_idioma_porcentaje_ganador": lang_percentage,

            # Comentarios y dificultad
            "numero_comentarios": safe_get(stats, 'numcomments'),
            "numero_valoraciones_peso": safe_get(stats, 'numweights'),
            "escala_dificultad_promedio": safe_get(stats, 'averageweight')
        }

        juegos.append(datos)
    return juegos

def obtener_juegos_por_batches(ids_juegos, batch_size=10, sleep_time=10):
    processed_last_ids = []

    for i in range(0, len(ids_juegos), batch_size):
        lote = ids_juegos[i:i+batch_size]
        print(f"Consultando IDs {lote}")
        datos = query_bgg_api(lote)

        if datos:
            df_lote = pd.DataFrame(datos)
            write_header = not archivo_csv.exists()
            try:
                df_lote.to_csv(archivo_csv, mode='a', header=write_header, index=False, encoding='utf-8')
                print(f"Guardados {len(df_lote)} juegos (append).")
                processed_last_ids.append(lote[-1])
                # Detectar IDs faltantes dentro del sub-batch
                try:
                    returned_ids = set(str(r.get('id_juego')) for r in datos if r.get('id_juego') is not None)
                    missing = [str(x) for x in lote if str(x) not in returned_ids]
                    if missing:
                        print(f"IDs faltantes en sub-batch {lote}: {missing}")
                        try:
                            with open(failed_ids_file, 'a', encoding='utf-8') as f:
                                for _id in missing:
                                    f.write(str(_id) + "\n")
                        except Exception as e:
                            print(f"No se pudo registrar missing IDs en failed_ids: {e}")
                except Exception as e:
                    print(f"Error al comprobar IDs devueltos para sub-batch {lote}: {e}")
            except Exception as e:
                print(f"Error al guardar sub-batch {lote}: {e}")
                try:
                    with open(failed_ids_file, 'a', encoding='utf-8') as f:
                        for _id in lote:
                            f.write(str(_id) + "\n")
                except Exception as e2:
                    print(f"No se pudo registrar failed_ids tras error de guardado: {e2}")
        else:
            print(f"No se obtuvieron datos para sub-batch {lote}.")
            try:
                # Registrar IDs fallidos para reintento posterior
                with open(failed_ids_file, 'a', encoding='utf-8') as f:
                    for _id in lote:
                        f.write(str(_id) + "\n")
            except Exception as e:
                print(f"No se pudo registrar failed_ids: {e}")

        # Esperar antes del siguiente sub-batch (politeness)
        time.sleep(sleep_time)

    return processed_last_ids

if __name__ == "__main__":
    ids_prueba = [1, 2, 3, 4, 5, 6]
    obtener_juegos_por_batches(ids_prueba, batch_size=10, sleep_time=5)