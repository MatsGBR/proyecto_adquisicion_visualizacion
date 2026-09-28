import pandas as pd
import re

df_eurofem_raw = pd.read_csv(r'..\datasetsWC26\2001eurocopa_fem_stats.csv')
df_lineups_raw = pd.read_csv(r'..\datasetsWC26\2026match_lineups.csv', sep=';')
df_register_raw = pd.read_csv(r'..\datasetsWC26\2026match_register.csv', sep=';')
df_teams_raw = pd.read_csv(r'..\datasetsWC26\2026nationalteams.csv', sep=',')
df_playerstats_raw = pd.read_csv(r'..\datasetsWC26\2026player_stats.csv', sep=';')
df_squads_raw = pd.read_csv(r'..\datasetsWC26\2026squads_and_players.csv', sep=';')
df_referees_raw = pd.read_csv(r'..\datasetsWC26\index_referees.csv', sep=';')
df_matches202_raw = pd.read_csv(r'..\datasetsWC26\matches_mundial202.csv', sep=',')
df_matches2026_raw = pd.read_csv(r'..\datasetsWC26\matches_mundial2026.csv', sep=';')
df_stages_raw = pd.read_csv(r'..\datasetsWC26\tournament_stages.csv', sep=',')
df_venues_raw = pd.read_csv(r'..\datasetsWC26\worldcup_venues.csv', sep=';')


partidos = pd.DataFrame(index=df_matches2026_raw['match_id'])
eventos = pd.DataFrame()
jugadores = pd.DataFrame()

#partidos

partidos = pd.merge(partidos, df_matches2026_raw[['match_id', 'date', 'stage_id', 'venue_id', 'home_team_id', 
                                                  'away_team_id', 'home_score', 'away_score', 'result_type', 
                                                  'home_penalty_score', 'away_penalty_score', 'referee_id']], on='match_id', how='left')
partidos = partidos.rename(columns={'match_id': 'index_partido', 'date': 'fecha_partido', 'stage_id': 'ronda', 
                                    'venue_id': 'estadio', 'home_team_id': 'seleccion_local', 'away_team_id': 'seleccion_visitante', 
                                    'home_score': 'marcador_local', 'away_score': 'marcador_visitante', 'result_type': 'prorroga', 
                                    'home_penalty_score': 'penalty_local', 'away_penalty_score': 'penalty_visitante', 
                                    'referee_id': 'arbitro_partido'})
partidos = partidos.drop_duplicates()

partidos = partidos.set_index('index_partido')

partidos['fecha_partido'] = partidos['fecha_partido'].replace({'de junio de': 'june', 'de julio de': 'july', 'T19:00:00Z':''}, regex=True)
partidos['fecha_partido'] = pd.to_datetime(partidos['fecha_partido'], format='mixed')

partidos['ronda'] = partidos['ronda'].replace({1: 'grupos', 2:'dieciseisavos', 3: 'octavos', 4:'cuartos', 5:'semifinal', 6:'tercero', 7:'final'})

df_venues_raw['venue_id'] = df_venues_raw['venue_id'].astype(int)

df_venues_map = df_venues_raw.set_index('venue_id')['city']
df_venues_map = df_venues_map.drop_duplicates()
partidos.insert(3, 'ciudad_partido', partidos['estadio'].map(df_venues_map))

df_venues_map = df_venues_raw.set_index('venue_id')['country']
df_venues_map = df_venues_map.drop_duplicates()
partidos.insert(4, 'pais_partido', partidos['estadio'].map(df_venues_map))

df_venues_map = df_venues_raw.set_index('venue_id')['stadium_name']
df_venues_map = df_venues_map.drop_duplicates()
partidos['estadio'] = partidos['estadio'].map(df_venues_map)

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

for col in partidos.columns:
    print()
    print(col)
    print('===========')
    print(partidos[col])
    print('===========')
    print()