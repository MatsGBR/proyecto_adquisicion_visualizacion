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

1. Los nombres de '2026player_stats.csv' tienen los acentos corruptos; los de '2026squads_and_players.csv' son correctos y son los que se usan.
2. Hay jugadores distintos con el mismo nombre (siete 'Mc' y dos 'Ali Ahmed'), así que los duplicados se buscan por 'player_id' y no por nombre.
3. Los 213 jugadores sin minutos tienen las estadísticas vacías: se rellenan con 0.
4. Hay 18 jugadores con calificación 0 habiendo jugado uno o dos minutos: no es una nota real, se trata como dato faltante y se imputa.
5. Faltan 90 valores de mercado, y los tiros y la calificación de 107 jugadores que sí han jugado.


            # - - - - - EVENTOS - - - - - #

1. Hay registros vacíos (sin partido, jugador ni tipo), varios de ellos con 'event_id' negativo: se eliminan.
2. Hay minutos imposibles (negativos o de 301 en adelante): se eliminan. Los registros sin minuto se conservan para imputarlos.
3. La revisión del VAR aparece escrita de dos formas ('VAR Review' y 'Review VAR'): se unifican.
4. Hay eventos repetidos con el mismo 'event_id'.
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

POSITIONS_MAPPING = {"GK": "Portero", "DEF": "Defensa", "MID": "Medio", "FWD": "Delantero"}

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

STAGES_TRANSLATION = {'Group Stage': 'Fase De Grupos', 'Round of 32': 'Dieciseisavos De Final', 'Round of 16': 'Octavos De Final',
                      'Quarter-finals': 'Cuartos De Final', 'Semi-finals': 'Semifinales', 'Third-place match': 'Tercer Puesto',
                      'Final': 'Final'}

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

# Columnas finales, en el orden del enunciado
PARTIDOS_COLUMNS = ['fecha_partido', 'ronda', 'estadio', 'ciudad_partido', 'pais_partido',
                    'seleccion_local', 'seleccion_visitante', 'marcador_local', 'marcador_visitante',
                    'prorroga', 'penalty_local', 'penalty_visitante', 'arbitro_partido']

JUGADORES_ESTADISTICAS = ['partidos_jugados', 'minutos_jugados', 'goles', 'asistencias', 'tiros',
                          'tarjetas_amarillas', 'tarjetas_rojas', 'paradas', 'goles_concedidos']

JUGADORES_COLUMNS = ['seleccion_nacional', 'club_jugador', 'partidos_seleccion', 'posicion',
                     'valor_mercado'] + JUGADORES_ESTADISTICAS + ['calificacion_media']

EVENTOS_COLUMNS = ['minuto_evento', 'index_partido', 'nombre_jugador', 'tipo_evento', 'seleccion_evento']

# Los penaltis de la tanda figuran en el minuto 121, así que es el máximo posible
MINUTO_MAXIMO = 121

# Variable con la que se estima la calificación de cada posición
REGRESION_POR_POSICION = {'Portero': 'paradas', 'Defensa': 'minutos_jugados',
                          'Medio': 'minutos_jugados', 'Delantero': 'goles'}

EVENTS_COLUMNS = ['event_id', 'minute', 'match_id', 'player_id', 'event_type', 'team_id']

EVENTS_COLUMNS_RENAMING = {'event_id': 'index_evento', 'minute': 'minuto_evento', 'match_id': 'index_partido',
                           'player_id': 'nombre_jugador', 'event_type': 'tipo_evento', 'team_id': 'seleccion_evento'}

EVENTS_MAP = {'english': ['Goal', 'Assist', 'Yellow Card', 'Red Card', 'Review VAR', 'VAR Review', 'Penalty Shootout Goal', 'Penalty Shootout Miss'],
              'espanol': ['Gol', 'Asistencia', 'Tarjeta amarilla', 'Tarjeta roja', 'Revision VAR', 'Revision VAR', 'Gol penalty', 'Fallo penalty']}

# Traducción de selecciones al español. Incluye variantes habituales del nombre en inglés
# (FIFA / ISO); las claves sobrantes no afectan al resultado.
TEAMS_TRANSLATION = {
    # Anfitriones
    "Canada": "Canadá", "Mexico": "México", "USA": "Estados Unidos", "United States": "Estados Unidos",
    # AFC
    "Australia": "Australia", "Iran": "Irán", "IR Iran": "Irán", "Japan": "Japón", "Jordan": "Jordania",
    "Qatar": "Catar", "Saudi Arabia": "Arabia Saudí", "South Korea": "Corea del Sur",
    "Korea Republic": "Corea del Sur", "Uzbekistan": "Uzbekistán", "Iraq": "Irak",
    # CAF
    "Algeria": "Argelia", "Cabo Verde": "Cabo Verde", "Cape Verde": "Cabo Verde",
    "Côte d'Ivoire": "Costa de Marfil", "Ivory Coast": "Costa de Marfil", "Egypt": "Egipto",
    "Ghana": "Ghana", "Morocco": "Marruecos", "Senegal": "Senegal", "South Africa": "Sudáfrica",
    "Tunisia": "Túnez", "DR Congo": "RD Congo", "Congo DR": "RD Congo",
    # CONCACAF
    "Curaçao": "Curazao", "Curacao": "Curazao", "Haiti": "Haití", "Panama": "Panamá",
    # CONMEBOL
    "Argentina": "Argentina", "Brazil": "Brasil", "Colombia": "Colombia", "Ecuador": "Ecuador",
    "Paraguay": "Paraguay", "Uruguay": "Uruguay",
    # OFC
    "New Zealand": "Nueva Zelanda",
    # UEFA
    "Austria": "Austria", "Belgium": "Bélgica", "Bosnia and Herzegovina": "Bosnia y Herzegovina",
    "Croatia": "Croacia", "Czechia": "Chequia", "Czech Republic": "Chequia", "England": "Inglaterra",
    "France": "Francia", "Germany": "Alemania", "Netherlands": "Países Bajos", "Norway": "Noruega",
    "Portugal": "Portugal", "Scotland": "Escocia", "Spain": "España", "Sweden": "Suecia",
    "Switzerland": "Suiza", "Türkiye": "Turquía", "Turkey": "Turquía",
    "Italy": "Italia", "Wales": "Gales",
}

# =====================================================================================
# 3. FUNCIONES AUXILIARES
# =====================================================================================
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

def crear_catalogo(df: pd.DataFrame, key: str, values: list) -> pd.DataFrame:
    """
    Recibe: un DataFrame, su columna identificadora y las columnas de texto que interesan.

    Devuelve: DataFrame con esas columnas y una única fila por identificador, listo para unir.
    """
    catalogo = df[[key] + values].dropna(subset=[key]).drop_duplicates()
    catalogo = catalogo.astype({key: int})
    for value in values:
        catalogo[value] = catalogo[value].str.strip()

    # Si un mismo identificador tiene varios valores, se avisa y se conserva el primero
    conflictos = catalogo[catalogo.duplicated(subset=key, keep=False)]
    if not conflictos.empty:
        print(f"Conflictos en {key}:\n{conflictos}")

    return catalogo.drop_duplicates(subset=key)

def unir(df: pd.DataFrame, catalogo: pd.DataFrame, columna: str, renombrar: dict) -> pd.DataFrame:
    """
    Une a df (por su columna identificadora 'columna') las columnas de un catálogo, renombradas
    según 'renombrar', que incluye la clave: {clave: columna, columna_catalogo: nombre_final}.
    La columna identificadora se elimina tras la unión.

    Comprueba que la unión no altera el número de filas y avisa de las que quedan sin pareja.

    Devuelve: nuevo DataFrame.
    """
    derecha = catalogo.rename(columns=renombrar)
    # validate='many_to_one' da error si la clave está repetida en el catálogo
    unido = df.merge(derecha, on=columna, how='left', validate='many_to_one', indicator=True)

    if len(unido) != len(df):
        raise ValueError(f"La unión por {columna} cambia las filas: {len(df)} -> {len(unido)}")

    sin_pareja = (unido['_merge'] == 'left_only').sum()
    if sin_pareja > 0:
        print(f"Aviso: {sin_pareja} filas sin pareja al unir por {columna}")

    return unido.drop(columns=[columna, '_merge'])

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
def crear_partidos(df_matches2026_raw, venues, referees, teams, stages):
    """
    Construye el DataFrame partidos: 13 columnas, índice index_partido.

    Devuelve: nuevo DataFrame; no modifica las entradas.
    """

    # Creamos el DataFrame de partidos usando df_matches2026_raw como base
    partidos = df_matches2026_raw[MATCHES_COLUMNS].drop_duplicates(subset=['match_id'])
    partidos['match_id'] = partidos['match_id'].astype(int)

    # Unimos los equipos, la ronda, el estadio y el árbitro a partir de sus identificadores
    partidos = unir(partidos, teams, 'home_team_id',
                    {'team_id': 'home_team_id', 'team_name': 'seleccion_local'})
    partidos = unir(partidos, teams, 'away_team_id',
                    {'team_id': 'away_team_id', 'team_name': 'seleccion_visitante'})
    partidos = unir(partidos, stages, 'stage_id', {'stage_name': 'ronda'})
    partidos = unir(partidos, venues, 'venue_id',
                    {'stadium_name': 'estadio', 'city': 'ciudad_partido', 'country': 'pais_partido'})
    partidos = unir(partidos, referees, 'referee_id', {'name': 'arbitro_partido'})

    # Renombramos el resto de columnas y fijamos el índice
    partidos = partidos.rename(columns=MATCHES_COLUMNS_RENAMING).set_index('index_partido')

    # Se normalizan las fechas, las rondas y los países
    partidos['fecha_partido'] = normalizar_fechas(partidos['fecha_partido'])
    partidos['ronda'] = partidos['ronda'].map(STAGES_TRANSLATION)
    partidos['pais_partido'] = partidos['pais_partido'].str.upper()

    # Hay un partido cuyo árbitro no consta en los datos originales
    partidos['arbitro_partido'] = partidos['arbitro_partido'].fillna('Desconocido')

    # Prórroga: si hubo penaltis, también hubo prórroga
    partidos['prorroga'] = partidos['prorroga'].map(MATCHES_AET_MAPPING)
    hubo_penaltis = partidos['penalty_local'].notna() | partidos['penalty_visitante'].notna()
    partidos['prorroga'] = partidos['prorroga'].mask(hubo_penaltis, 'SI')

    # Penaltis: 0 si no aplica; los valores originales están multiplicados por 10
    for columna in ['penalty_local', 'penalty_visitante']:
        partidos[columna] = partidos[columna].fillna(0)
        partidos[columna] = partidos[columna].mask(partidos[columna] >= 10, partidos[columna] / 10)
        partidos[columna] = partidos[columna].astype(int)

    return partidos[PARTIDOS_COLUMNS]

def crear_jugadores(df_playerstats_raw, df_squads_raw, teams):
    """
    Construye el DataFrame jugadores: 15 columnas más player_id como índice provisional.
    El índice definitivo (nombre_jugador) se fija tras las imputaciones, porque hay
    jugadores distintos que comparten nombre.

    Devuelve: nuevo DataFrame; no modifica las entradas.
    """

    # Los duplicados se buscan por identificador: hay jugadores distintos con el mismo nombre
    squads = df_squads_raw[SQUADS_COLUMNS].drop_duplicates(subset=['player_id'])
    stats = df_playerstats_raw[PLAYERS_STATS_COLUMNS].drop_duplicates(subset=['player_id'])

    # Unimos plantillas y estadísticas comprobando que no cambian las filas
    jugadores = squads.merge(stats, on='player_id', how='left', validate='one_to_one')
    if len(jugadores) != len(squads):
        raise ValueError(f"La unión de jugadores cambia las filas: {len(squads)} -> {len(jugadores)}")
    jugadores = unir(jugadores, teams, 'team_id', {'team_name': 'seleccion_nacional'})

    # Renombramos las columnas del df como nos piden
    jugadores = jugadores.rename(columns=PLAYERS_COLUMNS_RENAMING).set_index('player_id')
    jugadores['nombre_jugador'] = jugadores['nombre_jugador'].str.strip()
    jugadores['posicion'] = jugadores['posicion'].map(POSITIONS_MAPPING)

    # Tiros sin dato: como mínimo, tantos como goles (0 para quien no ha jugado)
    jugadores['tiros'] = jugadores['tiros'].fillna(jugadores['goles'])

    # Estadísticas sin dato (jugadores sin minutos, o paradas y goles concedidos de quien no es portero): 0
    jugadores[JUGADORES_ESTADISTICAS] = jugadores[JUGADORES_ESTADISTICAS].fillna(0).astype(int)

    # Un 0 de quien ha jugado no es una nota real: se deja como nulo para imputarlo después.
    # Quien no ha jugado no puede tener nota estimada: se queda a 0.
    ha_jugado = jugadores['minutos_jugados'] > 0
    jugadores['calificacion_media'] = (jugadores['calificacion_media']
                                       .mask(ha_jugado & (jugadores['calificacion_media'] == 0))
                                       .where(ha_jugado, 0))

    return jugadores[['nombre_jugador'] + JUGADORES_COLUMNS]

def crear_eventos(df_register_raw, players, teams):
    """
    Construye el DataFrame eventos: 5 columnas, índice index_evento.

    Devuelve: nuevo DataFrame; no modifica las entradas.
    """

    # Eliminamos los registros vacíos y los de identificador negativo
    eventos = df_register_raw[EVENTS_COLUMNS].dropna(subset=['match_id', 'player_id', 'event_type', 'team_id'])
    eventos = eventos[eventos['event_id'] > 0]

    # Eliminamos los minutos imposibles. Los nulos se conservan para imputarlos. Se hace antes
    # de quitar duplicados para no quedarnos con la copia errónea de un evento.
    eventos = eventos[eventos['minute'].isna() | eventos['minute'].between(0, MINUTO_MAXIMO)]
    eventos = eventos.drop_duplicates(subset=['event_id']).sort_values('event_id')
    eventos = eventos.astype({'event_id': int, 'match_id': int, 'player_id': int, 'team_id': int})

    # Unimos los nombres de jugadores y selecciones
    eventos = unir(eventos, players, 'player_id', {'player_name': 'nombre_jugador'})
    eventos = unir(eventos, teams, 'team_id', {'team_name': 'seleccion_evento'})

    # Renombramos las columnas y fijamos el índice
    eventos = eventos.rename(columns=EVENTS_COLUMNS_RENAMING).set_index('index_evento')

    # Traducimos los tipos de evento
    traduccion = dict(zip(EVENTS_MAP['english'], EVENTS_MAP['espanol']))
    eventos['tipo_evento'] = eventos['tipo_evento'].str.strip().map(traduccion)

    return eventos[EVENTOS_COLUMNS]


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
    
def imputacion_calificacion(jugadores: pd.DataFrame) -> pd.DataFrame:
    """
    Completa calificacion_media con una regresión lineal por posición, usando como variable
    explicativa la indicada en REGRESION_POR_POSICION. Sólo entrena con jugadores que han
    disputado minutos, para que los 0 de quienes no han jugado no sesguen el modelo.

    Devuelve: nuevo DataFrame con la columna completa (entre 0 y 10).
    """
    jugadores = jugadores.copy()
    nula = jugadores['calificacion_media'].isna()

    for posicion, x in REGRESION_POR_POSICION.items():
        en_posicion = (jugadores['posicion'] == posicion) & (jugadores['minutos_jugados'] > 0)
        train = jugadores[en_posicion & ~nula]
        predecir = en_posicion & nula
        if not predecir.any():
            continue

        model = LinearRegression().fit(train[[x]], train['calificacion_media'])
        prediccion = model.predict(jugadores.loc[predecir, [x]])
        jugadores.loc[predecir, 'calificacion_media'] = prediccion.clip(0, 10).round(2)

    return jugadores

def imputacion_interpolacion(df: pd.DataFrame, var: str, com: str) -> pd.DataFrame:
    """
    Completa los datos faltantes de var mediante interpolación lineal dentro de cada grupo
    de com (los eventos de un mismo partido). Si el nulo es el primero o el último del grupo,
    toma el valor conocido más cercano. El resultado se redondea a minutos enteros.

    Devuelve: nuevo DataFrame con la columna var completa.
    """
    df = df.copy()
    df[var] = (df.groupby(com)[var]
               .transform(lambda s: s.interpolate("linear", limit_direction="both"))
               .round()
               .astype(int))

    return df


# =====================================================================================
# 8. EXPORTACIÓN  (paso 8)
# =====================================================================================
def exportar(partidos, eventos, jugadores):
    """
    Exporta los tres DataFrames a Excel con los nombres exigidos.

    Devuelve: None
    """
    
    # Fecha en formato dd/mmmm/aa: el valor sigue siendo una fecha; sólo se cambia cómo la muestra Excel
    with pd.ExcelWriter(RUTA_SALIDA / "partidosWC26.xlsx", engine="openpyxl") as writer:
        partidos.to_excel(writer, sheet_name="partidos")
        hoja = writer.sheets["partidos"]
        cabeceras = [celda.value for celda in hoja[1]]
        letra = hoja.cell(row=1, column=cabeceras.index("fecha_partido") + 1).column_letter
        for celda in hoja[letra][1:]:
            celda.number_format = "dd/mmmm/yy"
        hoja.column_dimensions[letra].width = 18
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
    print("Exploración guardada en exploracion_inicial.txt")

    # Catálogos (una fila por identificador) que se unirán a los DataFrames
    teams = crear_catalogo(datos['teams'], 'team_id', ['team_name'])
    teams['team_name'] = teams['team_name'].map(TEAMS_TRANSLATION)
    # Nombres de la plantilla: los de playerstats tienen los acentos corruptos
    players = crear_catalogo(datos['squads'], 'player_id', ['player_name'])
    referees = crear_catalogo(datos['referees'], 'referee_id', ['name'])
    stages = crear_catalogo(datos['stages'], 'stage_id', ['stage_name'])
    venues = crear_catalogo(datos['venues'], 'venue_id', ['stadium_name', 'city', 'country'])

    partidos = crear_partidos(datos["matches2026"], venues, referees, teams, stages)
    jugadores = crear_jugadores(datos["playerstats"], datos["squads"], teams)
    eventos = crear_eventos(datos["register"], players, teams)

    # Imputaciones
    jugadores = imputacion_media(jugadores, "valor_mercado", "seleccion_nacional")
    jugadores = imputacion_calificacion(jugadores)
    eventos = imputacion_interpolacion(eventos, "minuto_evento", "index_partido")

    # Ya sin imputaciones pendientes, el nombre pasa a ser el índice
    jugadores = jugadores.set_index("nombre_jugador")

    exportar(partidos, eventos, jugadores)