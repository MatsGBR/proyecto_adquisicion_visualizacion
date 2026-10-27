import pandas as pd
import funciones as f
from pathlib import Path # Librería que ayuda con problemas de paths
import webbrowser

BASE = Path(__file__).resolve().parent.parent / "datasetsWC26" # Marcamos como punto de inicio el main, desde ahí buscará

df_eurofem_raw = pd.read_csv(BASE / "2001eurocopa_fem_stats.csv")
df_lineups_raw = pd.read_csv(BASE / "2026match_lineups.csv", sep=";")
df_register_raw = pd.read_csv(BASE / "2026match_register.csv", sep=";")
df_teams_raw = pd.read_csv(BASE / "2026nationalteams.csv", sep=",")
df_playerstats_raw = pd.read_csv(BASE / "2026player_stats.csv", sep=";")
df_squads_raw = pd.read_csv(BASE / "2026squads_and_players.csv", sep=";")
df_referees_raw = pd.read_csv(BASE / "index_referees.csv", sep=";")
df_matches202_raw = pd.read_csv(BASE / "matches_mundial202.csv", sep=",")
df_matches2026_raw = pd.read_csv(BASE / "matches_mundial2026.csv", sep=";")
df_stages_raw = pd.read_csv(BASE / "tournament_stages.csv", sep=",")
df_venues_raw = pd.read_csv(BASE / "worldcup_venues.csv", sep=";")


if __name__ == "__main__":

    partidos = f.crear_partidos(df_matches2026_raw, df_referees_raw, df_teams_raw, df_venues_raw)
    jugadores = f.crear_jugadores(df_teams_raw, df_playerstats_raw, df_squads_raw)
    eventos = f.crear_eventos(df_register_raw, df_squads_raw, df_teams_raw)

    out = Path("partidos.html").resolve()
    partidos.to_html(out)
    webbrowser.open(out.as_uri())

    print(partidos)
    print(jugadores)
    print(eventos)