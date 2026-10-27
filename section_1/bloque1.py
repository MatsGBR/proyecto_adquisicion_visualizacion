"""
Bloque 1 — Proyecto Colaborativo AyVD · Mundial 2026
Recopilación, limpieza y tratamiento de datasets.

Ejecución:  python bloque1.py   (desde cualquier carpeta; las rutas son relativas al script)
Entrada:    carpeta con los CSV de datasetsWC26.zip
Salida:     partidosWC26.xlsx, eventosWC26.xlsx, jugadoresWC2026.xlsx
"""

# =====================================================================================
# 1. IMPORTS Y RUTAS
# =====================================================================================
from pathlib import Path
import pandas as pd
from sklearn.linear_model import LinearRegression
import contextlib
import re

# Rutas relativas a la ubicación de este script: el repositorio debe poder
# ejecutarse en cualquier equipo (requisito del Bloque 4).
CARPETA_SCRIPT = Path(__file__).parent
RUTA_DATOS = CARPETA_SCRIPT.parent / "datasetsWC26"
RUTA_SALIDA = CARPETA_SCRIPT


# =====================================================================================
# 2. CONSTANTES
# =====================================================================================
# TODO: ETAPA B: aquí irán los diccionarios de traducción (rondas, posiciones, eventos).
# En la etapa A se quedan donde están, dentro de cada función.

CONCLUSIONES = """
Las conclusiones que se llevarán a cabo serán acerca de las columnas relevantes para el análisis.

            # - - - - - PARTIDOS - - - - - #

1. Observamos que hay fechas en todo tipo de formatos e idiomas en la columna de 'date' del DataFrame obtenido al leer 'matches_mundial2026.csv'.
2. Hay numerosos ID de estadios que están repetidos múltiples veces en la columna de 'stage_id' del DataFrame obtenido de 'worldcup_venues.csv'.
3. Hay nombres de países que están en minúscula en la columan de 'country' del DataFrame obtenido de 'worldcup_venues.csv'.
4. Hay valores de las columnas 'home_team_id' y 'away_team_id' del DataFrame de 'matches_mundial2026.csv' repetidos.
5. Hay números surrealistas de penaltis en las columnas 'home_penalti_score' y 'away_penalti_score' del DataFrame 'matches_mundial2026.csv'
que se creen ser 10 veces mayor que el verdadero valor.
6. Hay IDs de árbitros que están repetidos en la columna 'referee_id' del DataFrame obtenido del documento 'matches_mundial2026.csv'.


            # - - - - - JUGADORES - - - - - #

1. 
2. 
3. 


            # - - - - - EVENTOS - - - - - #

1. 
2. 
3. 
"""

MATCHES_COLUMNS = ['match_id', 'date', 'stage_id', 'venue_id', 'home_team_id',
                   'away_team_id', 'home_score', 'away_score', 'result_type',
                   'home_penalty_score', 'away_penalty_score', 'referee_id']

MATCHES_COLUMNS_RENAMING = {'match_id': 'index_partido', 'date': 'fecha_partido', 'stage_id': 'ronda', 
                            'venue_id': 'estadio', 'home_team_id': 'seleccion_local', 'away_team_id': 
                            'seleccion_visitante', 'home_score': 'marcador_local', 'away_score': 
                            'marcador_visitante', 'result_type': 'prorroga', 'home_penalty_score': 
                            'penalty_local', 'away_penalty_score': 'penalty_visitante', 
                            'referee_id': 'arbitro_partido'}

MATCHES_AET_MAPPING = {'Regular': 'NO', 'AET': 'SI'}

MESES_EN     = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
MESES_EN_ABR = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)"
MESES_ES     = r"(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|sep?tiembre|octubre|noviembre|diciembre)"
MESES = {"jun": 6, "jul": 7}

PATRONES_FECHA = {
    "barra (dd/mm o mm/dd)": r"^(?P<n1>\d{1,2})/(?P<n2>\d{1,2})/(?P<anio>\d{4})$",   # dos números: el orden se decide después (regla jun/jul)
    "punto dd.mm.aaaa":      r"^(?P<dia>\d{1,2})\.(?P<mes>\d{1,2})\.(?P<anio>\d{4})$",
    "guion mm-dd-aaaa":      r"^(?P<mes>\d{1,2})-(?P<dia>\d{1,2})-(?P<anio>\d{4})$",
    "iso aaaa-mm-ddThh":     r"^(?P<anio>\d{4})-(?P<mes>\d{2})-(?P<dia>\d{2})T",
    "compacto aaaammdd":     r"^(?P<anio>\d{4})(?P<mes>\d{2})(?P<dia>\d{2})$",
    "dd Month aaaa":         rf"^(?P<dia>\d{{1,2}})\s+(?P<mes>{MESES_EN})\s+(?P<anio>\d{{4}})$",
    "Month dd, aaaa":        rf"^(?P<mes>{MESES_EN})\s+(?P<dia>\d{{1,2}})(?:st|nd|rd|th)?,\s*(?P<anio>\d{{4}})$",
    "Mon dd aaaa":           rf"^(?P<mes>{MESES_EN_ABR})\.?\s+(?P<dia>\d{{1,2}})\s+(?P<anio>\d{{4}})$",
    "dd-mon-aa":             rf"^(?P<dia>\d{{1,2}})-(?P<mes>{MESES_EN_ABR})-(?P<anio>\d{{2}})$",
    "dd de mes de aaaa":     rf"^(?P<dia>\d{{1,2}})\s+de\s+(?P<mes>{MESES_ES})\s+de\s+(?P<anio>\d{{4}})$",
}

STAGES_TRANSLATION = {'Group Stage': 'fase de grupos', 'Round of 32': 'treintaidosavos', 'Round of 16': 'dieciseisavos',
                      'Quarter-finals': 'cuartos de final', 'Semi-finals': 'semifinales', 'Third-place match': 'tercer puesto',
                      'Final': 'final'}

SQUADS_COLUMNS = ['player_id', 'player_name', 'team_id', 'club_team', 'caps', 'position', 'market_value_eur']

PLAYERS_STATS_COLUMNS = ['player_id', 'matches_played', 'minutes_played', 'goals', 'assists', 'shots',
                         'yellow_cards', 'red_cards', 'saves', 'goals_conceded', 'average_rating']

PLAYERS_COLUMNS_RENAMING = {'player_name': 'nombre_jugador', 'team_id': 'seleccion_nacional',
                              'club_team': 'club_jugador', 'caps': 'partidos_seleccion',
                              'position': 'posicion', 'market_value_eur': 'valor_mercado',
                              'matches_played': 'partidos_jugados', 'minutes_played': 'minutos_jugados',
                              'goals': 'goles', 'assists': 'asistencias', 'shots': 'tiros',
                              'yellow_cards': 'tarjetas_amarillas', 'red_cards': 'tarjetas_rojas',
                              'saves': 'paradas', 'goals_conceded': 'goles_concedidos',
                              'average_rating': 'calificacion_media'}

EVENTS_COLUMNS = ['event_id', 'minute', 'match_id', 'player_id', 'event_type', 'team_id']

EVENTS_COLUMNS_RENAMING = {'event_id': 'index_evento', 'minute': 'minuto_evento', 'match_id': 'index_partido',
                           'player_id': 'nombre_jugador', 'event_type': 'tipo_evento', 'team_id': 'seleccion_evento'}

EVENTS_MAP = {'english': ['Goal', 'Assist', 'Yellow Card', 'Red Card', 'Review VAR', 'Penalty Shootout Goal', 'Penalty Shootout Miss'],
              'espanol': ['gol', 'asistencia', 'tarjeta amarilla', 'tarjeta roja', 'revision var', 'gol penalty', 'fallo penalty']}

# =====================================================================================
# 3. FUNCIONES AUXILIARES
# =====================================================================================
# TODO: ETAPA B: crear_mapa() y mapear().
def exploracion_inicial(df: pd.DataFrame):
    """
    Recibe: un DataFrame.

    Devuelve: nada, muestra por pantalla un análisis superficial del DataFrame recibido y su tamaño.
    """
    print("\n")
    print("#" + " -" * 5 + " .INFO() " + "- " * 5 + "#")
    df.info()

    print("\n")
    print("#" + " -" * 5 + " .NUNIQUE() " + "- " * 5 + "#")
    print(df.nunique(dropna=False))

    print("\n")
    print("#" + " -" * 5 + " .VALUE_COUNTS() " + "- " * 5 + "#")
    for column in df:
        print(f">> {column.upper()} <<")
        print(df[column].value_counts(dropna=False).head(20))
        print()

    print("#" + " -" * 5 + " .DESCRIBE() " + "- " * 5 + "#")
    print(df.describe())
    
    print("\n")

def crear_mapa(df: pd.DataFrame, key, value):
    mapa = (df
            .dropna(subset=[key, value])
            .astype({key: int})
            .drop_duplicates(subset=key)
            .set_index(key)[value])
    mapa = mapa.str.strip()
    return mapa

def normalizar_fechas(serie):
    """
    Recibe: Serie de fechas en formatos mezclados.
    Devuelve: Serie datetime con el mismo índice.
    Identifica el formato de cada registro con PATRONES_FECHA (paso 6 del enunciado).
    """
    fechas = serie.astype(str).str.strip()
    partes = pd.DataFrame(index=fechas.index)
    formato = pd.Series(pd.NA, index=fechas.index, dtype="object")

    for nombre, patron in PATRONES_FECHA.items():
        extraido = fechas.str.extract(patron, flags=re.IGNORECASE)
        encaja = extraido["anio"].notna()
        formato.loc[encaja] = nombre
        partes = partes.combine_first(extraido)

    barra = partes["n1"].notna()
    n2 = pd.to_numeric(partes["n2"])
    dia_primero = barra & n2.isin([6, 7])
    mes_primero = barra & ~n2.isin([6, 7])

    partes.loc[dia_primero, "dia"] = partes.loc[dia_primero, "n1"]
    partes.loc[dia_primero, "mes"] = partes.loc[dia_primero, "n2"]
    partes.loc[mes_primero, "dia"] = partes.loc[mes_primero, "n2"]
    partes.loc[mes_primero, "mes"] = partes.loc[mes_primero, "n1"]

    mes_num = pd.to_numeric(partes["mes"], errors="coerce")
    mes_txt = partes["mes"].str[:3].str.lower().map(MESES)
    mes = mes_num.fillna(mes_txt)

    anio = pd.to_numeric(partes["anio"])
    anio = anio.where(anio >= 100, anio + 2000)   # 26 -> 2026
    dia = pd.to_numeric(partes["dia"])

    resultado = pd.to_datetime(
        pd.DataFrame({"year": anio, "month": mes, "day": dia}),
        errors="coerce")

    return resultado

# =====================================================================================
# 4. CARGA DE DATOS
# =====================================================================================
def cargar_datos():
    """
    Lee todos los CSV del Mundial 2026.

    Devuelve: diccionario {nombre: DataFrame}, uno por fichero.
    """

    df_eurofem_raw = pd.read_csv(RUTA_DATOS / "2001eurocopa_fem_stats.csv", sep=",")
    df_lineups_raw = pd.read_csv(RUTA_DATOS / "2026match_lineups.csv", sep=";")
    df_register_raw = pd.read_csv(RUTA_DATOS / "2026match_register.csv", sep=";")
    df_teams_raw = pd.read_csv(RUTA_DATOS / "2026nationalteams.csv", sep=",")
    df_playerstats_raw = pd.read_csv(RUTA_DATOS / "2026player_stats.csv", sep=";")
    df_squads_raw = pd.read_csv(RUTA_DATOS / "2026squads_and_players.csv", sep=";")
    df_referees_raw = pd.read_csv(RUTA_DATOS / "index_referees.csv", sep=";")
    df_matches202_raw = pd.read_csv(RUTA_DATOS / "matches_mundial202.csv", sep=",")
    df_matches2026_raw = pd.read_csv(RUTA_DATOS / "matches_mundial2026.csv", sep=";")
    df_stages_raw = pd.read_csv(RUTA_DATOS / "tournament_stages.csv", sep=",")
    df_venues_raw = pd.read_csv(RUTA_DATOS / "worldcup_venues.csv", sep=";")

    datos = {"matches2026": df_matches2026_raw, "referees": df_referees_raw, "teams": df_teams_raw, "venues": df_venues_raw,
             "playerstats": df_playerstats_raw, "squads": df_squads_raw, "register": df_register_raw, "eurofem": df_eurofem_raw,
             "lineups": df_lineups_raw, "stages": df_stages_raw, "matches202": df_matches202_raw}

    return datos


# =====================================================================================
# 5. EXPLORACIÓN INICIAL
# =====================================================================================
# TODO: Terminar las conclusiones
def explorar(datos):
    """
    Exploración inicial de todos los datasets: contenido, formato y tamaño.

    datos: diccionario devuelto por cargar_datos()
    Devuelve: None (imprime por pantalla)
    """
    # AÑADIR A LA EXPLORACIÓN INICIAL: los .info(), .describe(), .head(), value_counts() que tengáis.
    # Recordad: en un .py no existe display(); usad print().
    
    for name, df in datos.items():
        name_up = name.upper()
        print("*"*10 + " EXPLORACIÓN INICIAL DE " + f"DF_{name_up} " + "*"*10)
        exploracion_inicial(df)

    print(CONCLUSIONES)


# =====================================================================================
# 6. CONSTRUCCIÓN Y LIMPIEZA  (pasos 2–6)
# =====================================================================================
# TODO: Debugear y organizar/limpiar
def crear_partidos(df_matches2026_raw, df_referees_raw, df_teams_raw, df_venues_raw):
    """
    Construye el DataFrame partidos: 13 columnas, índice index_partido.

    Devuelve: nuevo DataFrame; no modifica las entradas.
    """
    
    # Creamos el DataFrame de partidos usando df_matches2026_raw como base
    partidos = df_matches2026_raw[MATCHES_COLUMNS]
    
    # Renombramos las columnas
    partidos = partidos.rename(columns=MATCHES_COLUMNS_RENAMING)

    # Transformamos la columna index_partido a int y la marcamos cómo índice del DataFrame
    partidos['index_partido'] = partidos['index_partido'].astype("int8")
    partidos = (partidos
                .drop_duplicates(subset='index_partido')
                .set_index('index_partido'))

    # Mapeamos los equipos
    partidos['seleccion_local'] = (partidos['seleccion_local']
                                   .map(crear_mapa(datos['teams'], 'team_id', 'team_name')))
    partidos['seleccion_visitante'] = (partidos['seleccion_visitante']
                                       .map(crear_mapa(datos['teams'], 'team_id', 'team_name')))
    partidos['seleccion_local'] = partidos['seleccion_local'].str.strip().str.capitalize()
    partidos['seleccion_visitante'] = partidos['seleccion_visitante'].str.strip().str.capitalize()

    # Se mapean las fechas y se escriben en el fórmate escogido
    partidos['fecha_partido'] = normalizar_fechas(partidos['fecha_partido'])

    # Reemplazamos cada número con la fase a la que representa
    partidos['ronda'] = (partidos['ronda']
                         .map(crear_mapa(datos['stages'], 'stage_id', 'stage_name'))
                         .map(STAGES_TRANSLATION))

    # Limpiando y asociando las ciudades, los países y los estadios
    venues = (df_venues_raw
            .assign(venue_id=lambda d: d['venue_id'].astype(int))
            .drop_duplicates(subset='venue_id')
            .set_index('venue_id'))
    partidos.insert(3, 'ciudad_partido', partidos['estadio'].map(venues['city'].str.strip()))
    partidos.insert(4, 'pais_partido',   partidos['estadio'].map(venues['country'].str.strip().str.upper()))
    partidos['estadio'] = partidos['estadio'].map(venues['stadium_name'].str.strip())
    
    # Prórroga
    partidos['prorroga'] = partidos['prorroga'].map(MATCHES_AET_MAPPING)
    hubo_penaltis = partidos['penalty_local'].notna() | partidos['penalty_visitante'].notna()
    partidos['prorroga'] = partidos['prorroga'].mask(hubo_penaltis, 'SI')
    
    # Tratamos las columnas de los penalties
    ## Penaltis locales
    partidos['penalty_local'] = partidos['penalty_local'].fillna(0)
    partidos['penalty_local'] = partidos['penalty_local'].mask(partidos['penalty_local'] >= 10, partidos['penalty_local'] / 10)
    partidos['penalty_local'] = partidos['penalty_local'].astype('int8')
    ## Penaltis visitantes
    partidos['penalty_visitante'] = partidos['penalty_visitante'].fillna(0)
    partidos['penalty_visitante'] = partidos['penalty_visitante'].mask(partidos['penalty_visitante'] >= 10, partidos['penalty_visitante'] / 10)
    partidos['penalty_visitante'] = partidos['penalty_visitante'].astype('int8')

    return partidos

def crear_jugadores(df_teams_raw, df_playerstats_raw, df_squads_raw):
    """
    Construye el DataFrame jugadores: 15 columnas, índice nombre_jugador.

    Devuelve: nuevo DataFrame; no modifica las entradas.
    """

    # Creamos el df de los dfs que ya tenemos
    jugadores = pd.merge(df_squads_raw[SQUADS_COLUMNS], 
                        df_playerstats_raw[PLAYERS_STATS_COLUMNS], on='player_id', how='left')

    # Renombramos las columnas del df como nos piden
    jugadores = jugadores.rename(columns=PLAYERS_COLUMNS_RENAMING)

    # Eliminamos jugadores duplicados y hacemos de los nombres los índices
    jugadores = jugadores.drop_duplicates(subset='nombre_jugador')
    jugadores = jugadores.set_index('nombre_jugador')

    # 
    df_teams_map = df_teams_raw.set_index('team_id')['team_name']
    df_teams_map = df_teams_map[df_teams_map.index.notna()]
    df_teams_map = df_teams_map.drop_duplicates()
    jugadores['seleccion_nacional'] = jugadores['seleccion_nacional'].astype(int)
    jugadores['seleccion_nacional'] = jugadores['seleccion_nacional'].map(df_teams_map)

    df_position_map = pd.DataFrame({'short': ['GK', 'DEF', 'MID', 'FWD'], 'espanol': ['portero', 'defensa', 'medio', 'delantero']})
    df_position_map = df_position_map.set_index('short')['espanol']
    df_position_map = df_position_map[df_position_map.index]
    jugadores['posicion'] = jugadores['posicion'].map(df_position_map)

    jugadores = jugadores.drop(columns=['player_id'])

    return jugadores

def crear_eventos(df_register_raw, df_squads_raw, df_teams_raw):
    """
    Construye el DataFrame eventos: 5 columnas, índice index_evento.

    Devuelve: nuevo DataFrame; no modifica las entradas.
    """

    # Creamos el df
    eventos = df_register_raw[EVENTS_COLUMNS]

    # Renombramos las columnas
    eventos = eventos.rename(columns=EVENTS_COLUMNS_RENAMING)
    
    # Transformamos y eliminamos los eventos duplicados
    eventos['index_evento'] = eventos['index_evento'].astype(int)
    eventos = eventos.drop_duplicates(subset='index_evento')
    eventos = eventos.set_index('index_evento')
    eventos = eventos[eventos['index_partido'].notna()]

    df_player_map = df_squads_raw.set_index('player_id')['player_name']
    df_player_map = df_player_map.drop_duplicates()
    eventos['nombre_jugador'] = eventos['nombre_jugador'].astype(int)
    eventos['nombre_jugador'] = eventos['nombre_jugador'].map(df_player_map)

    df_event_map = pd.DataFrame(EVENTS_MAP)
    df_event_map = df_event_map.set_index('english')['espanol']
    df_event_map = df_event_map[df_event_map.index]
    eventos['tipo_evento'] = eventos['tipo_evento'].map(df_event_map)

    df_teams_map = df_teams_raw.set_index('team_id')['team_name']
    df_teams_map = df_teams_map[df_teams_map.index.notna()]
    df_teams_map = df_teams_map.drop_duplicates()
    eventos['seleccion_evento'] = eventos['seleccion_evento'].astype(int)
    eventos['seleccion_evento'] = eventos['seleccion_evento'].map(df_teams_map)

    tiempo_imposible = eventos['minuto_evento'] < 0
    eventos['minuto_evento'] = eventos['minuto_evento'].mask(tiempo_imposible, pd.NA).dropna()

    return eventos


# =====================================================================================
# 7. IMPUTACIONES  (paso 7)
# =====================================================================================
def imputacion_media(df: pd.DataFrame, var: str, com: str) -> pd.DataFrame:
    """
    Completa los datos faltantes de la columna var de un dataframe mediante una imputación 
    por la media de todos los datos que tenga en comúm el dato de com.

    Devuelve: Un dataframe con los datos de la columna var completos
    """
    for data in df[com].value_counts().keys(): # hacemos las medias de los que tienen lo mismo en com
        df.loc[df[com] == data, var] = df.loc[df[com] == data, var].fillna(df.loc[df[com] == data][var].mean())

    return df
    
def imputacion_regresion(df: pd.DataFrame, y: str, x: str) -> pd.DataFrame:
    """
    Completa los datos faltantes de la columna y de un dataframe mediante una imputación
    entrenando un modelo de regresión con los datos que compartan el mismo valor en la 
    columna x.
    
    Devuelve: Un dataframe con los datos de la columna y completos.
    """
    df_train = df.dropna(subset=[x, y]) #quitamos los valores nulos para poder entrenar el modelo
    model = LinearRegression().fit(
        df_train[[x]],
        df_train[y]
    )
    mask = df[y].isna()
    df_predict = df.copy()
    df_predict[x] = df_predict[x].fillna(df_predict[x].mean()) #rellenamos con la media porque no puede tener valores nulos x
    df.loc[mask, y] = model.predict(df_predict.loc[mask, [x]])

    return df

def imputacion_interpolacion(df: pd.DataFrame, var: str) -> pd.DataFrame:
    """
    Completa los datos faltantes de var de un dataframe mediante una imputación por
    interpolación local.
    

    Devuelve: Un dataframe con los datos de la columna var completos
    """
    df[var] = df[var].interpolate("linear")

    return df
    

# =====================================================================================
# 8. EXPORTACIÓN  (paso 8)
# =====================================================================================
def exportar(partidos, eventos, jugadores):
    """
    Exporta los tres DataFrames a Excel con los nombres exigidos.

    Devuelve: None
    """
    
    partidos.to_excel(RUTA_SALIDA / "partidosWC26.xlsx")
    jugadores.to_excel(RUTA_SALIDA / "jugadoresWC2026.xlsx")
    eventos.to_excel(RUTA_SALIDA / "eventosWC26.xlsx")


# =====================================================================================
# EJECUCIÓN
# =====================================================================================
if __name__ == "__main__":
    datos = cargar_datos()

    # La exploración genera mucha salida: se guarda en un fichero en lugar de la terminal
    with open(RUTA_SALIDA / "exploracion_inicial.txt", "w", encoding="utf-8") as f, \
         contextlib.redirect_stdout(f):
        explorar(datos)
    print("Exploración guardada en exploracion.txt")

    partidos = crear_partidos(datos["matches2026"], datos["referees"],
                              datos["teams"], datos["venues"])
    jugadores = crear_jugadores(datos["teams"], datos["playerstats"], datos["squads"])
    eventos = crear_eventos(datos["register"], datos["squads"], datos["teams"])

    jugadores = imputacion_media(jugadores, "valor_mercado", "seleccion_nacional")
    jugadores.loc[jugadores["posicion"] == "portero"] = imputacion_regresion(jugadores.loc[jugadores["posicion"] == "portero"], "calificacion_media", "paradas")
    jugadores.loc[jugadores["posicion"] == "defensa"] = imputacion_regresion(jugadores.loc[jugadores["posicion"] == "defensa"], "calificacion_media", "minutos_jugados")
    jugadores.loc[jugadores["posicion"] == "medio"] = imputacion_regresion(jugadores.loc[jugadores["posicion"] == "medio"], "calificacion_media", "minutos_jugados")
    jugadores.loc[jugadores["posicion"] == "delantero"] = imputacion_regresion(jugadores.loc[jugadores["posicion"] == "delantero"], "calificacion_media", "goles")
    eventos = imputacion_interpolacion(eventos, "minuto_evento")
    
    exportar(partidos, eventos, jugadores)