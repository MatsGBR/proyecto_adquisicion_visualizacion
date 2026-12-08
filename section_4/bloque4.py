import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import requests
import re
import streamlit as st
from plotly.graph_objects import Figure

HEADERS = {"User-Agent": "clase-imat-adquisicion/1.0 (docencia, Comillas ICAI)"}
sesion = requests.Session()
sesion.headers.update(HEADERS)
CARPETA_PADRE = Path(__file__).resolve().parent.parent
RUTA_PARTIDOS = CARPETA_PADRE / "datasets_preparados" / "partidosWC26.xlsx"
RUTA_CSV = CARPETA_PADRE / "section_4" / "coordenadas_estadios.csv"
RUTA_JUGADORES = CARPETA_PADRE / "section_4" / "jugadores_api.csv"

URL_MAPS = "https://nominatim.openstreetmap.org/search"
URL_FUTBOL = "https://api.football-data.org/v4/competitions"

#código de cada competición en la API con su nombre y la temporada (año en el que empieza)
COMPETICIONES = {
    "WC": ("Mundial", 2026),
    "PD": ("Liga Española", 2025),
    "PL": ("Liga Inglesa", 2025),
    "BL1": ("Liga Alemana", 2025),
    "SA": ("Liga Italiana", 2025),
    "FL1": ("Liga Francesa", 2025)
}

MESES = {1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio", 7: "Julio",
         8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"}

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


def buscar_jugadores(codigo: str, token: str) -> pd.DataFrame:
    """
    Recibe el código de una competición y el token de la API y devuelve
    un dataframe con los jugadores de todos los equipos que participan
    en ella. Si la consulta falla el dataframe está vacío.
    """
    competicion, temporada = COMPETICIONES[codigo]
    jug_dict = {"id": [], "nombre": [], "fecha_nacimiento": [], "equipo": [], "competicion": [], "extraido_en": []}

    #con una sola consulta la API devuelve todos los equipos
    r = sesion.get(
        f"{URL_FUTBOL}/{codigo}/teams",
        params={"season": temporada},
        headers={"X-Auth-Token": token},
        timeout=30
    )
    time.sleep(1)

    try:
        r.raise_for_status()
    except requests.HTTPError as e:
        print("HTTPError:", e)
        return pd.DataFrame(jug_dict)

    for equipo in r.json()["teams"]:
        for jugador in equipo["squad"]:
            jug_dict["id"].append(jugador["id"])
            jug_dict["nombre"].append(jugador["name"])
            jug_dict["fecha_nacimiento"].append(jugador["dateOfBirth"])
            jug_dict["equipo"].append(equipo["name"])
            jug_dict["competicion"].append(competicion)
            jug_dict["extraido_en"].append(datetime.now().isoformat(timespec="seconds"))

    return pd.DataFrame(jug_dict)


def cargar_estadios() -> pd.DataFrame:
    """
    Devuelve un dataframe con las coordenadas de los estadios. Si no están
    guardadas en el csv las busca en la API y las guarda.
    """
    if RUTA_CSV.is_file():
        coord_estadios = pd.read_csv(RUTA_CSV)
    else:
        partidos = pd.read_excel(RUTA_PARTIDOS)
        estadios_completo = list(partidos["estadio"].unique())
        estadios_api = limpiar_nombres(estadios_completo)
        coord_estadios = buscar_coordenadas(estadios_api)
        coord_estadios.to_csv(RUTA_CSV, index=False)

    return coord_estadios


def cargar_jugadores() -> pd.DataFrame:
    """
    Devuelve un dataframe con los jugadores del Mundial y de las 5 grandes
    ligas. Si no están guardados en el csv pide el token, los busca en la API
    y los guarda. Si no se han podido obtener el dataframe está vacío.
    """
    if RUTA_JUGADORES.is_file():
        return pd.read_csv(RUTA_JUGADORES)

    token = st.text_input("Token de football-data.org: ", type="password")
    if token == "":
        st.text("Hace falta un token para descargar los jugadores.")
        return pd.DataFrame()

    lista_df = []
    for codigo in COMPETICIONES:
        df = buscar_jugadores(codigo, token)
        if df.empty: #si falta una competición no guardamos nada para no tener datos incompletos
            st.text(f"No se han podido descargar los jugadores de {codigo}.")
            return pd.DataFrame()
        lista_df.append(df)

    jugadores = pd.concat(lista_df, ignore_index=True)
    jugadores.to_csv(RUTA_JUGADORES, index=False)

    return jugadores


def datos_nacimientos(df: pd.DataFrame) -> pd.DataFrame:
    """
    Recibe los jugadores de la API y devuelve los del Mundial con las
    columnas del mes y el trimestre en el que nacieron.
    """
    df = df[df["competicion"] == "Mundial"]
    df = df.dropna(subset=["fecha_nacimiento"]).copy()

    #la fecha viene como aaaa-mm-dd, así que el mes son los caracteres 5 y 6
    df["num_mes"] = [int(fecha[5:7]) for fecha in df["fecha_nacimiento"]]
    df["trimestre"] = [f"Trimestre {(mes - 1)//3 + 1}" for mes in df["num_mes"]]

    return df


def datos_ligas(df: pd.DataFrame) -> pd.DataFrame:
    """
    Recibe los jugadores de la API y devuelve los del Mundial con una
    columna que indica en cuál de las 5 grandes ligas juegan.
    """
    mundial = df[df["competicion"] == "Mundial"].copy()
    ligas = df[df["competicion"] != "Mundial"]

    #un jugador tiene el mismo id en su selección y en su club, así que no hace falta comparar nombres
    liga_map = {}
    for id_jugador, liga in zip(ligas["id"], ligas["competicion"]):
        liga_map[id_jugador] = liga

    mundial["liga"] = mundial["id"].map(liga_map).fillna("Otras ligas")

    return mundial


def datos_mapa(df: pd.DataFrame, partidos: pd.DataFrame, filter_round: str) -> pd.DataFrame:
    """
    Recibe los estadios con las coordenadas y añade las
    columnas de goles y partidos jugados en la ronda elegida.
    Quita los estadios en los que no se ha jugado.
    """
    df = df.copy()
    if filter_round != "Todas":
        partidos = partidos[partidos["ronda"] == filter_round]

    df["partidos"] = [len(partidos[partidos["estadio"] == n]) for n in df["nombre"]]
    df["goles"] = [
        partidos[partidos["estadio"] == n]["marcador_local"].sum() +
        partidos[partidos["estadio"] == n]["marcador_visitante"].sum()
        for n in df["nombre"]
    ]

    return df[df["partidos"] > 0]


def barras_meses(df: pd.DataFrame) -> Figure:
    """
    Crea un gráfico de barras con los jugadores nacidos en cada mes.
    """
    df_meses = df["num_mes"].value_counts().reset_index().sort_values(by="num_mes")
    df_meses["mes"] = df_meses["num_mes"].map(MESES)

    fig = px.bar(
        df_meses,
        x="mes",
        y="count",
        text="count",
        labels={"mes": "Mes de nacimiento", "count": "Jugadores"},
        title="Jugadores del Mundial por mes de nacimiento"
    )
    #línea con los jugadores que habría si naciesen los mismos cada mes
    fig.add_hline(y=len(df)/12, line_dash="dash", annotation_text="Reparto uniforme")

    return fig


def circular_trimestres(df: pd.DataFrame) -> Figure:
    """
    Crea un gráfico circular con los jugadores nacidos en cada trimestre.
    """
    fig = px.pie(
        data_frame=df["trimestre"].value_counts().reset_index(),
        names="trimestre",
        values="count",
        title="Jugadores del Mundial por trimestre de nacimiento"
    )

    return fig


def barras_ligas(df: pd.DataFrame) -> Figure:
    """
    Crea un gráfico de barras con los jugadores del Mundial que hay en cada una de las 5 grandes ligas.
    """
    df = df[df["liga"] != "Otras ligas"]

    fig = px.bar(
        df["liga"].value_counts().reset_index(),
        x="liga",
        y="count",
        color="liga",
        text="count",
        labels={"liga": "Liga", "count": "Jugadores"},
        title="Jugadores del Mundial en las 5 grandes ligas"
    )

    return fig


def barras_selecciones(df: pd.DataFrame) -> Figure:
    """
    Crea un gráfico de barras apiladas con la distribución de los
    jugadores de cada selección entre las ligas.
    """
    df = df.groupby(["equipo", "liga"])["id"].count().reset_index()

    fig = px.bar(
        df,
        x="equipo",
        y="id",
        color="liga",
        labels={"equipo": "Selección", "id": "Jugadores", "liga": "Liga"},
        title="Distribución de los jugadores de cada selección entre las ligas"
    )

    return fig


def circular_seleccion(df: pd.DataFrame, seleccion: str) -> Figure:
    """
    Crea un gráfico circular con la distribución de los jugadores de
    una selección entre las ligas.
    """
    df = df[df["equipo"] == seleccion]

    fig = px.pie(
        data_frame=df["liga"].value_counts().reset_index(),
        names="liga",
        values="count",
        title=f"Ligas de los jugadores de {seleccion}"
    )

    return fig


def barras_mundiales(df: pd.DataFrame) -> Figure:
    """
    Crea un gráfico de barras que compara el porcentaje de jugadores de
    las 5 grandes ligas en los tres últimos mundiales.
    """
    #los datos de 2018 y 2022 son los del enunciado
    mundiales = pd.DataFrame({
        "mundial": ["Mundial 2018", "Mundial 2022", "Mundial 2026"],
        "totales": [736, 831, len(df)],
        "grandes_ligas": [385, 417, len(df[df["liga"] != "Otras ligas"])]
    })
    mundiales["porcentaje"] = (mundiales["grandes_ligas"]/mundiales["totales"]*100).round(1)

    fig = px.bar(
        mundiales,
        x="mundial",
        y="porcentaje",
        text="porcentaje",
        hover_data={"totales": True, "grandes_ligas": True},
        labels={"mundial": "Mundial", "porcentaje": "% de jugadores en las 5 grandes ligas"},
        title="Peso de las 5 grandes ligas en cada Mundial"
    )

    return fig


def mapa_estadios(df: pd.DataFrame, filter_round: str) -> Figure:
    """
    Crea un mapa de Norteamérica con una burbuja en cada estadio. El tamaño
    depende de los partidos jugados y el color de los goles marcados.
    """
    fig = px.scatter_geo(
        df,
        lat="lat",
        lon="lon",
        size="partidos",
        color="goles",
        hover_name="nombre",
        hover_data={"partidos": True, "goles": True, "lat": False, "lon": False},
        scope="north america",
        color_continuous_scale="Viridis",
        height=700,
        title=f"Estadios del Mundial (ronda: {filter_round})"
    )

    return fig


def ejercicio3():
    st.title("Ejercicio 3")
    """
    Distribución de la fecha de nacimiento de los jugadores del Mundial
    """
    jugadores = cargar_jugadores()
    if jugadores.empty:
        return

    nacimientos = datos_nacimientos(jugadores)

    #creamos y mostramos las figuras
    fig1 = barras_meses(nacimientos)
    st.plotly_chart(
        fig1,
        width="stretch",
        key="Grafico de barras de meses"
    )

    fig2 = circular_trimestres(nacimientos)
    st.plotly_chart(
        fig2,
        width="stretch",
        key="Grafico circular de trimestres"
    )

    primera_mitad = len(nacimientos[nacimientos["num_mes"] <= 6])
    st.text(f"{primera_mitad} de {len(nacimientos)} jugadores ({primera_mitad/len(nacimientos)*100:.1f}%) nacieron en la primera mitad del año.")
    """
    Conclusiones:

    Se puede observar que los atletas nacidos a principio del año están sobrerepresentados apoyando
    los estudios realizados. Esto se puede deber a qué a la hora de empezar deportes en el colegio,
    al soler estar organizado por años naturales o escolares, los niños de principio del año (enero 
    o junio) están más desarrollados que los del final lo que les da una ventaja a la hora de competir.

    Aunque sea significativo la diferencia en cantidad no es immensa y seguramente solo afecte
    a los jugadores menos talentosos y no debería disuadir a nadie de perseguir sus sueños
    deportivos. Además este fenómeno sea más significativo en fútbol que en ningún otro deporte
    por la especialización temprana que suele ocurrir.
    """

def ejercicio4():
    st.title("Ejercicio 4")
    """
    Jugadores del Mundial en las 5 grandes ligas
    """
    jugadores = cargar_jugadores()
    if jugadores.empty:
        return

    mundial = datos_ligas(jugadores)
    grandes = len(mundial[mundial["liga"] != "Otras ligas"])
    st.text(f"{grandes} de los {len(mundial)} jugadores del Mundial juegan en las 5 grandes ligas.")

    #creamos y mostramos las figuras
    fig3 = barras_ligas(mundial)
    st.plotly_chart(
        fig3,
        width="stretch",
        key="Grafico de barras de ligas"
    )

    """
    Distribución de los jugadores de cada selección
    """
    fig4 = barras_selecciones(mundial)
    st.plotly_chart(
        fig4,
        width="stretch",
        key="Grafico de barras de selecciones"
    )

    #creamos la cajita para seleccionar la selección
    select_team = st.selectbox("Selecciona una selección: ", options=list(mundial["equipo"].unique()))
    fig5 = circular_seleccion(mundial, select_team)
    st.plotly_chart(
        fig5,
        width="stretch",
        key="Grafico circular de seleccion"
    )

    """
    Comparación con los mundiales anteriores
    """
    fig6 = barras_mundiales(mundial)
    st.plotly_chart(
        fig6,
        width="stretch",
        key="Grafico de barras de mundiales"
    )

    """
    Conclusiones:

    Aunque las 5 grandes tienen claramente más representación que todo el resto,
    esto es menor de lo que esperaba. Un fenómeno que era esperable es que cada
    liga esta sobrerepresentada en su propia selección en aproximadamente la misma
    cantidad en todas las selecciones. La diferencia entre las 5 grandes ligas y el 
    resto es, que a diferencia del resto, las 5 grandes tienen representación en
    casi todas las selecciones y no solo en las de su país de origen.

    Así podemos concluir que como norma general los jugadores tienden a quedarse
    en su liga nacional con la excepción de que tengan la oportunidad de ir a
    jugar a una de las grandes ligas europeas.
    """


def ejercicio7():
    st.title("Ejercicio 7")
    """
    Mapa de los estadios del Mundial
    """
    partidos = pd.read_excel(RUTA_PARTIDOS)
    coord_estadios = cargar_estadios()

    #creamos la cajita para seleccionar la ronda
    opc_rondas = ["Todas"] + list(partidos["ronda"].unique())
    select_round = st.selectbox("Selecciona una ronda del mundial: ", options=opc_rondas)

    #creamos y mostramos la figura
    estadios = datos_mapa(coord_estadios, partidos, select_round)
    fig7 = mapa_estadios(estadios, select_round)
    st.plotly_chart(
        fig7,
        width="stretch",
        key="Mapa de estadios"
    )


def main():
    #preparamos la página web de streamlit
    st.set_page_config(
        page_title="Bloque 4",
        layout="wide"
    )

    #creamos las páginas y el menú de navegación
    ej_3 = st.Page(ejercicio3, title="Ejercicio 3: Nacimientos")
    ej_4 = st.Page(ejercicio4, title="Ejercicio 4: Ligas")
    ej_7 = st.Page(ejercicio7, title="Ejercicio 7: Mapa", default=True)
    pg = st.navigation({"Bloque 4": [ej_3, ej_4, ej_7]})

    #runeamos la página
    pg.run()


if __name__ == "__main__": 
    main()
