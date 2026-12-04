import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
import re

HEADERS = {"User-Agent": "clase-imat-adquisicion/1.0 (docencia, Comillas ICAI)"}
sesion = requests.Session()
sesion.headers.update(HEADERS)
CARPETA_PADRE = Path(__file__).parent.parent
RUTA_PARTIDOS = CARPETA_PADRE / "datasets_preparados" / "partidosWC26.xlsx"
RUTA_CSV = CARPETA_PADRE / "section_4" / "coordenadas_estadios.csv"

URL_MAPS = "https://nominatim.openstreetmap.org/search"

def limpiar_nombres(estadios: list[str]) -> dict[str, str]:
    """
    Recibe una lista con los nombres de los estadios que limpia
    para devolver un df con los nombres preparados para que
    los busque la API.
    """
    pattern = re.compile(r"\(([^)]+)\)")
    estadios_limpio = {}

    for n in estadios:
        nombre = re.search(pattern, n)
        if nombre:
            estadios_limpio[n] = nombre.group(1)
        else:
            print(f"{n} no sigue el formato esperado")

    return estadios_limpio



def buscar_coordenadas(estadios: dict[str, str]) -> pd.DataFrame:
    """
    Recibe un diccionario con los nombres de los estadios de
    dos maneras por si de una no la encuentra devuelve un 
    dataframe con las coordenadas.
    """
    coord_dict = {"nombre": [], "lat": [], "lon": [], "extraido_en": []}
    for entero, limpio in estadios.items():
        datos = []
        for i in (limpio, entero):
            params = {
                "q": i,
                "format": "json",
                "limit": 1,
                "countrycodes": "us,ca,mx"
            }
            r = sesion.get(URL_MAPS, params=params, timeout=10)
            time.sleep(1)
            
            try:
                r.raise_for_status()
            except requests.HTTPError as e:
                print("HTTPError:", e)
                continue
            
            datos = r.json()
            if datos != []:
                break
        else:
            print(entero, " no ha podido ser encontrado.")
            continue
                    

        datos = datos[0]
        coord_dict["nombre"].append(entero)
        coord_dict["lat"].append(float(datos["lat"]))
        coord_dict["lon"].append(float(datos["lon"]))
        coord_dict["extraido_en"].append(datetime.now().isoformat(timespec="seconds"))

    return pd.DataFrame(coord_dict)


def datos_mapa(df: pd.DataFrame):
    """
    Recibe los estadios con las coordenadas y añade las
    columnas de goles y 
    """


def main():
    partidos = pd.read_excel(RUTA_PARTIDOS)
    estadios_completo = list(partidos["estadio"].unique())

    if RUTA_CSV.is_file():
        coord_estadios = pd.read_csv(RUTA_CSV)
    else:
        estadios_api = limpiar_nombres(estadios_completo)
        coord_estadios = buscar_coordenadas(estadios_api)
        coord_estadios.to_csv(RUTA_CSV, index=False)


if __name__ == "__main__": 
    main()