import pandas as pd

#####################################################################################################################
# Creación del DataFrame partidos

def crear_partidos(df_matches2026_raw, df_referees_raw, df_teams_raw, df_venues_raw):

    # Creamos el DataFrame de partidos usando df_matches2026_raw como base
    partidos = df_matches2026_raw[['match_id', 'date', 'stage_id', 'venue_id', 'home_team_id', 'away_team_id', 
                                   'home_score', 'away_score', 'result_type', 'home_penalty_score', 
                                   'away_penalty_score', 'referee_id']]
    
    # Renombramos las columnas
    partidos = partidos.rename(columns={'match_id': 'index_partido', 'date': 'fecha_partido', 'stage_id': 'ronda', 
                                        'venue_id': 'estadio', 'home_team_id': 'seleccion_local', 'away_team_id': 
                                        'seleccion_visitante', 'home_score': 'marcador_local', 'away_score': 
                                        'marcador_visitante', 'result_type': 'prorroga', 'home_penalty_score': 
                                        'penalty_local', 'away_penalty_score': 'penalty_visitante', 
                                        'referee_id': 'arbitro_partido'})
    
    partidos = partidos.drop_duplicates()

    # Transformamos la columna index_partido a int y la marcamos cómo índice del DataFrame
    partidos['index_partido'] = partidos['index_partido'].astype(int)
    partidos = partidos.set_index('index_partido')

    # Se hace algo con las fechas
    partidos['fecha_partido'] = partidos['fecha_partido'].replace({'de junio de': 'june', 'de julio de': 'july', 'T19:00:00Z':''}, regex=True)
    partidos['fecha_partido'] = pd.to_datetime(partidos['fecha_partido'], format='mixed')

    # Reemplazamos cada número con la fase a la que representa
    partidos['ronda'] = partidos['ronda'].replace({1: 'grupos', 2:'dieciseisavos', 3: 'octavos', 4:'cuartos', 5:'semifinal', 6:'tercero', 7:'final'})

    # Limpiando y asociando las ciudades, los países y los estadios
    venues = (df_venues_raw
          .assign(venue_id=lambda d: d['venue_id'].astype(int))
          .drop_duplicates(subset='venue_id')
          .set_index('venue_id'))

    partidos.insert(3, 'ciudad_partido', partidos['estadio'].map(venues['city'].str.strip()))
    partidos.insert(4, 'pais_partido',   partidos['estadio'].map(venues['country'].str.strip().str.upper()))
    partidos['estadio'] = partidos['estadio'].map(venues['stadium_name'].str.strip())

    df_teams_map = df_teams_raw.set_index('team_id')['team_name']
    df_teams_map = df_teams_map[df_teams_map.index.notna()]
    df_teams_map = df_teams_map.drop_duplicates()
    partidos['seleccion_local'] = partidos['seleccion_local'].astype(int)
    partidos['seleccion_local'] = partidos['seleccion_local'].map(df_teams_map)
    partidos['seleccion_visitante'] = partidos['seleccion_visitante'].astype(int)
    partidos['seleccion_visitante'] = partidos['seleccion_visitante'].map(df_teams_map)

    partidos['marcador_local'] = partidos['marcador_local'].astype(int)

    partidos['marcador_visitante'] = partidos['marcador_visitante'].astype(int)

    partidos['prorroga'] = partidos['prorroga'].map({'Regular': 'NO', 'AET': 'SI'})

    partidos['penalty_local'] = partidos['penalty_local'].fillna(0)
    partidos['penalty_local'] = partidos['penalty_local'].astype(int)

    partidos['penalty_visitante'] = partidos['penalty_visitante'].fillna(0)
    partidos['penalty_visitante'] = partidos['penalty_visitante'].astype(int)

    df_referees_map = df_referees_raw.set_index('referee_id')['name']
    df_referees_map = df_referees_map.drop_duplicates()
    partidos['arbitro_partido'] = partidos['arbitro_partido'].map(df_referees_map)

    return partidos

#####################################################################################################################
# Creación del DataFrame jugadores

def crear_jugadores(df_teams_raw, df_playerstats_raw, df_squads_raw):
    jugadores = pd.merge(df_squads_raw[['player_id', 'player_name', 'team_id', 'club_team', 'caps', 'position', 
                                        'market_value_eur']], 
                        df_playerstats_raw[['player_id', 'matches_played', 'minutes_played', 'goals', 'assists', 
                                            'shots', 'yellow_cards', 'red_cards', 'saves', 'goals_conceded',
                                            'average_rating']], on='player_id', how='left')
    
    jugadores = jugadores.rename(columns={'player_name': 'nombre_jugador', 'team_id': 'seleccion_nacional',
                                          'club_team': 'club_jugador', 'caps': 'partidos_seleccion',
                                          'position': 'posicion', 'market_value_eur': 'valor_mercado',
                                          'matches_played': 'partidos_jugados', 'minutes_played': 'minutos_jugados',
                                          'goals': 'goles', 'assists': 'asistencias', 'shots': 'tiros',
                                          'yellow_cards': 'tarjetas_amarillas', 'red_cards': 'tarjetas_rojas',
                                          'saves': 'paradas', 'goals_conceded': 'goles_concedidos',
                                          'average_rating': 'calificacion_media'})
    
    jugadores = jugadores.drop_duplicates()
    jugadores = jugadores.set_index('nombre_jugador')

    df_teams_map = df_teams_raw.set_index('team_id')['team_name']
    df_teams_map = df_teams_map[df_teams_map.index.notna()]
    df_teams_map = df_teams_map.drop_duplicates()
    jugadores['seleccion_nacional'] = jugadores['seleccion_nacional'].astype(int)
    jugadores['seleccion_nacional'] = jugadores['seleccion_nacional'].map(df_teams_map)

    df_position_map = pd.DataFrame({'short': ['GK', 'DEF', 'MID', 'FWD'], 'espanol': ['portero', 'defensa', 'medio', 'delantero']})
    df_position_map = df_position_map.set_index('short')['espanol']
    df_position_map = df_position_map[df_position_map.index]
    jugadores['posicion'] = jugadores['posicion'].map(df_position_map)

    jugadores['valor_mercado'] = jugadores['valor_mercado'].fillna('-1')
    jugadores['valor_mercado'] = jugadores['valor_mercado'].astype(float)
    

    for stats in ['partidos_seleccion', 'partidos_jugados', 'minutos_jugados', 'goles', 'asistencias', 'tiros',
                  'tarjetas_amarillas', 'tarjetas_rojas', 'paradas', 'goles_concedidos', 'calificacion_media']:
        jugadores[stats] = jugadores[stats].fillna('-1')
        jugadores[stats] = jugadores[stats].astype(int)

    jugadores = jugadores.drop(columns=['player_id'])

    return jugadores


#####################################################################################################################
# Creación del DataFrame eventos

def crear_eventos(df_register_raw, df_squads_raw, df_teams_raw):
    eventos = df_register_raw[['event_id', 'minute', 'match_id', 'player_id', 'event_type', 'team_id']]
    eventos = eventos.rename(columns={'event_id': 'index_evento', 'minute': 'minuto_evento', 'match_id': 'index_partido',
                                      'player_id': 'nombre_jugador', 'event_type': 'tipo_evento', 'team_id': 'seleccion_evento'})
    eventos = eventos.drop_duplicates()

    eventos['index_evento'] = eventos['index_evento'].astype(int)
    eventos = eventos.set_index('index_evento')
    eventos = eventos[eventos['index_partido'].notna()]

    eventos['minuto_evento'] = eventos['minuto_evento'].fillna('-1')
    eventos['minuto_evento'] = eventos['minuto_evento'].astype(int)

    eventos['index_partido'] = eventos['index_partido'].astype(int)

    df_player_map = df_squads_raw.set_index('player_id')['player_name']
    df_player_map = df_player_map.drop_duplicates()
    eventos['nombre_jugador'] = eventos['nombre_jugador'].astype(int)
    eventos['nombre_jugador'] = eventos['nombre_jugador'].map(df_player_map)

    df_event_map = pd.DataFrame({'english': ['Goal', 'Assist', 'Yellow Card', 'Red Card', 'Review VAR', 'Penalty Shootout Goal', 'Penalty Shootout Miss'],
                                 'espanol': ['gol', 'asistencia', 'tarjeta amarilla', 'tarjeta roja', 'revision var', 'gol penalty', 'fallo penalty']})
    df_event_map = df_event_map.set_index('english')['espanol']
    df_event_map = df_event_map[df_event_map.index]
    eventos['tipo_evento'] = eventos['tipo_evento'].map(df_event_map)

    df_teams_map = df_teams_raw.set_index('team_id')['team_name']
    df_teams_map = df_teams_map[df_teams_map.index.notna()]
    df_teams_map = df_teams_map.drop_duplicates()
    eventos['seleccion_evento'] = eventos['seleccion_evento'].astype(int)
    eventos['seleccion_evento'] = eventos['seleccion_evento'].map(df_teams_map)

    return eventos


