import pandas as pd
import plotly.express as px
import streamlit as st


def barras_partido(df: pd.DataFrame, index_partido: int, equipos: list[str]) -> Figure:
    """
    Crea un gráfico de barras que muestra para un partido los eventos que suceden en el mismo.
    
    Recibe:
        - df: el df de eventos
        - index_partido: el índice del partido que se va a evaluar
        - Equipos que juegan en el partido
    Retorna:
        - fig: El gráfico de barras en plotly
    """
    #primero sacamos del df los eventos del partido que nos importa
    df = df[df['index_partido']==index_partido].copy()
    df["altura"] = 1 #para que las barras tengan altura

    #Creamos la figura
    fig = px.bar(
        df, 
        orientation='v',
        x="minuto_evento", 
        y="altura",
        color="tipo_evento",
        barmode="group",
        hover_data={"nombre_jugador": True, "minuto_evento": True, "tipo_evento": True, "altura": False, "seleccion_evento": True},
        title=f"Línea temporal en el partido {equipos[0]}-{equipos[1]}"
    )

    fig.update_layout(
        yaxis_showticklabels=False,
        yaxis_title=""
    )
    return fig

def mapa_calor_eventos(df: pd.DataFrame, round_map: pd.DataFrame, filter_event: str, filter_round: str) -> Figure:
    """
    Crea un mapa de calor de los eventos durante un partido.
    Recibe:
        - df: los datos a representar
        - round_map: df que mapea el índice del partido a su ronda en el torneo
        - filter_event: El evento que queremos representar
        - filter_round: La ronda queremos representar
    Retorna:
        - fig: el mapa de calor en una fiugra de plotly
    """
    #sacamos los datos que queremos del df
    df = df[["minuto_evento", "tipo_evento", "index_partido"]]
    df["index_partido"] = df["index_partido"].map(round_map) #cambia el índice del partido por su ronda
    df["altura"] = 1 #para pasarselo como y

    #aplicamos los filtros seleccionados
    if filter_event != "Todos":
        df = df[df["tipo_evento"] == filter_event]

    if filter_round != "Todas":
        df = df[df["index_partido"] == filter_round]

    #Creamos la figura
    fig = px.density_heatmap(
        df,
        x="minuto_evento",
        y="altura",
        title=f"Concentracion de {filter_event} en {filter_round}",
        nbinsx=90,
        color_continuous_scale="Viridis",
    )
    fig.update_layout(
            yaxis_showticklabels=False,
            yaxis_title=""
        )

    return fig

def circular_eventos(df: pd.DataFrame, seleccion: str) -> Figure:
    """
    Crea un gráfico circular que muestra para una selección la distribución de
    todos los eventos asociados en el mundial.
    Recibe:
        - df: los datos a representar
        - seleccion: seleccion del cual queremos representar los datos
    Retorna:
        - fig: figura de plotly del gráfico circular
    """
    #primero filtramos los datos de la seleccion
    df = df[df["seleccion_evento"] == seleccion]

    #creamos la figura
    fig = px.pie(
        data_frame=df["tipo_evento"].value_counts().reset_index(),
        names="tipo_evento",
        values="count",
        title=f"Distribución de eventos de {seleccion}"
    )

    return fig




if __name__=='__main__':
    #cargamos los dataframes creados en el bloque anterior
    partidos = pd.read_excel(r'datasets_preparados/partidosWC26.xlsx')
    jugadores = pd.read_excel(r'datasets_preparados/jugadoresWC26.xlsx')
    eventos = pd.read_excel(r'datasets_preparados/eventosWC26.xlsx')

    #Preparamos la página web de streamlit
    st.set_page_config(
        page_title="Análisis mundial",
        layout="wide"
    )

    """
    Análisis 1
    """

    """
    Grafico de barras de los eventos de un partido
    """
    #creamos las cajitas para seleccionar las selecciones del partido
    opc_equipos = partidos["seleccion_local"].unique()
    select_local = st.selectbox("Selecciona la selección local: ", options=opc_equipos)
    select_visit = st.selectbox("Selecciona la selección visitante: ", options=opc_equipos)
    
    #filtramos por los equipos seleccionados y si el partido existe lo representamos
    partidos_filtrados = partidos[(partidos["seleccion_local"] == select_local) & (partidos["seleccion_visitante"] == select_visit)]
    if not partidos_filtrados.empty:
        for idx in partidos_filtrados["index_partido"]: #por si acaso los equipos han jugado varios partidos 
            #creamos y mostramos la figura
            fig1 = barras_partido(eventos, idx, [select_local, select_visit])
            st.plotly_chart(
                fig1,
                width="stretch",
                key=f"Línea temporal del partido {idx}",
                on_select="rerun",
                selection_mode=("points","box")
            )
    else:
        st.text("Los equipos seleccionados no han jugado partidos.")


    """
    Mapa de calor que muestra la densidad de eventos a lo largo del tiempo de partido
    """
    #Como en el df de eventos no se encuentra la fase del torneo creamos un df que mapea el índice del partido a la fase
    round_map = partidos["ronda"]

    #Creamos las cajitas para seleccionar evento y fase
    opc_rondas = list(partidos["ronda"].unique()) + ["Todas"]
    opc_eventos = list(eventos["tipo_evento"].unique()) + ["Todos"]
    select_round = st.selectbox("Selecciona una ronda del mundial: ", options=opc_rondas)
    select_event = st.selectbox("Selecciona un tipo de evento: ", options=opc_eventos)

    #Creamos y mostramos la figura
    fig2 = mapa_calor_eventos(eventos, round_map, select_event, select_round)
    st.plotly_chart(
        fig2,
        width="stretch",
        key="Mapa de calor de eventos",
        on_select="rerun",
    )

    """
    Gráfico circular que muestra la distribución de todos los eventos asociados a una selección
    """
    #Creamos la cajita para seleccionar la selección
    selec_team = st.selectbox("Selecciona una selección del mundial: ", options=opc_equipos)

    #Creamos y mostramos la figura
    fig3 = circular_eventos(eventos, selec_team)
    st.plotly_chart(
        fig3,
        width="stretch",
        key="Grafico circular de eventos",
        on_select="rerun",
    )

