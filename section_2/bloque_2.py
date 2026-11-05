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

def dispersion_jugadores(df: pd.DataFrame, filter: list[str], color) -> Figure:
    """
    Crea un gráfico de dispersión que enfrenta el valor de mercado con la calificacion
    media de los jugadores que hayan jugado más de 180 minutos.
    Recibe:
        - df: los datos a representar
        - filter: una lista de tres elementos indicando si se quiere filtrar por alguna 
        posicion, seleccion o nº de partidos jugados.
    Retorna:
        - fig: figura de plotly del gráfico de disperisón.
    """
    #primero tenemos que quitar los jugadores que hayan jugado menos de 180 minutos y aplicar los filtros seleccionados
    df = df[df["minutos_jugados"] >= 180]
    if filter[0] != "Todos":
        df = df[df["seleccion_nacional"] == filter[0]]
    if filter[1] != "Todos":
        df = df[df["partidos_jugados"] >= filter[1]]
    if filter[2] != "Todos":
        df = df[df["posicion"] == filter[2]]

    #creamos la figura
    fig = px.scatter(
        data_frame=df,
        x="valor_mercado",
        y="calificacion_media",
        color=color,
        hover_data={"seleccion_nacional": True, "nombre_jugador": True},
        title=f"Gráfico de dispersión de jugadores de la seleccion {filter[0]} en la posición {filter[2]} que han jugado al menos {filter[1]} partidos"
    )

    return fig

def barras_top15(df: pd.DataFrame, metrica: str) -> Figure:
    """
    Crea un gráfico de barras de los 15 jugadores con la métrica indicada
    más alta.
    Recibe:
        - df: el dataframe con los datos a representar
        - metrica: la métrica que se quiere estudiar
    Retorna:
        - fig: la figura de pyplot del gráfico de barras
    """
    #cogemos los 15 primeros
    df = df.sort_values(by=metrica, ascending=True).tail(15)

    #creamos el gráfico
    fig = px.bar(
        data_frame=df,
        orientation="h",
        x=metrica,
        y="nombre_jugador",
        hover_data={"minutos_jugados": True, "goles": ("goles" in metrica), "asistencias": ("asistencias" in metrica), "tarjetas_rojas": ("tarjetas_rojas" in metrica), "tarjetas_amarillas": ("tarjetas_amarillas" in metrica)},
        text="pos_valor_mercado",
    )

    return fig

def burbujas_jugadores(df: pd.DataFrame, bubble: str, filter: list[str]) -> Figure:
    """
    Crea un gráfica de burbujas que relaciona minutos jugados, calificacion media y valor de mercado.
    Es posible también filtrar por selección y posición. Además, los jugadores que han marcado, están
    de un color distinto.
    Recibe:
        - df: los datos a representar.
        - bubble: cual de lás métricas se usa para el tamaño de las burbujas.
        - filter: Si se aplica algún filtro por selección o posición
    Devuelve:
        - fig: La figura de pyplot con el gráfico
    """
    #Aplicamos los filtros
    if filter[0] != "Todos":
        df = df[df["seleccion_nacional"] == filter[0]]
    if filter[1] != "Todas":
        df = df[df["posicion"] == filter[1]]

    #definimos los ejes
    axis = ["calificacion_media", "minutos_jugados", "valor_mercado"]
    axis.remove(bubble)

    #añadimos una columna para el color
    df["minimo_goles"] = df["goles"] > 0

    #creamos el gráfico
    fig = px.scatter(
        data_frame=df,
        x=axis[0],
        y=axis[1],
        size=bubble,
        color="minimo_goles",
        hover_name="nombre_jugador",
        hover_data={"seleccion_nacional": True, "posicion": True}
    )

    return fig

def cajas_tarjetas(df_partidos: pd.DataFrame, df_eventos: pd.DataFrame) -> Figure:
    """
    Crea un diagrama de cajas que muestra la distribución del número de tarjetas por partido
    agrupado por ronda del mundial.
    Recibe:
        - df_partidos: dataframe con los datos de los partidos a representar.
        - df_eventos: dataframe con los datos de las tarjetas sacados.
    Retorna:
        - fig: la figura de plotly con el gráfico.
    """
    #primero sumamos la cantidad de tarjetas
    df_partidos["suma_tarjetas"] = [
        len(df_eventos[(df_eventos["index_partido"] == i) & (df_eventos["tipo_evento"] == "Red Card")]) + #filtra las tarjetas rojas de un partido
        len(df_eventos[(df_eventos["index_partido"] == i) & (df_eventos["tipo_evento"] == "Yellow Card")]) #filtra las tarjetas amarillas de un partido
        for i in df_partidos["index_partido"] #recorre todos los partidos
        ]

    #Creamos el gráfico
    fig = px.box(
        df_partidos,
        x="ronda",
        y="suma_tarjetas",
        color="ronda",
        points="all",
        notched=True,
        title="Diagrama de cajas de las tarjetas rojas",
        hover_data={"seleccion_local": True, "seleccion_visitante": True}
    )

    return fig

def dispersion_arbitros(df_partidos: pd.DataFrame, df_eventos: pd.DataFrame, filtro: list[str]) -> Figure:
    """
    Define un “Índice de Invervención Arbitral". Y crea un gráfico de dispersión que representa 
    para cada árbitro (eje Y) el valor en sus partidos arbitrados (eje X) y la media del índice. 
    """
    #aplicamos los filtros primero
    if filtro[0] != "Todas":
        df_partidos = df_partidos[(df_partidos["seleccion_local"] == filtro[0]) | (df_partidos["seleccion_visitante"] == filtro[0])]
    if filtro[1] != "Todas":
        df_partidos = df_partidos[df_partidos["ronda"] == filtro[1]]

    #Pesos del índice
    pesos_eventos = {
        "Yellow Card": 1.0,
        "Red Card": 3.0,
        "VAR Review": 1.0,
        "Goal": 0.2
    }

    #Calcular el índice por partido
    df_eventos_filtrado = df_eventos[df_eventos["tipo_evento"].isin(pesos_eventos)].copy()
    df_eventos_filtrado["puntos"] = df_eventos_filtrado["tipo_evento"].map(pesos_eventos)

    puntos_por_partido = df_eventos_filtrado.groupby("index_partido")["puntos"].sum()
    df_partidos["indice_intervencion"] = df_partidos["index_partido"].map(puntos_por_partido).fillna(0)

    #Preparar el DataFrame de partidos individuales
    df_matches = df_partidos[["arbitro_partido", "indice_intervencion", "index_partido"]].rename(
        columns={"indice_intervencion": "indice"}
    )
    df_matches["tipo"] = "Partido Individual"

    #Preparar el DataFrame de medias por árbitro
    df_medias = (
        df_partidos.groupby("arbitro_partido")["indice_intervencion"]
        .mean()
        .reset_index()
        .rename(columns={"indice_intervencion": "indice"})
    )
    df_medias["index_partido"] = "Media"
    df_medias["tipo"] = "Media del Árbitro"

    #Combinar ambos DataFrames para Plotly Express
    df_combinado = pd.concat([df_matches, df_medias], ignore_index=True)

    #Obtener el orden del eje Y basado en la media de cada árbitro
    orden_arbitros = df_medias.sort_values(by="indice")["arbitro_partido"].tolist()

    #Crear el gráfico con Plotly Express
    fig = px.scatter(
        df_combinado,
        x="indice",
        y="arbitro_partido",
        color="tipo",
        symbol="tipo",
        category_orders={"arbitro": orden_arbitros}, # Ordena el eje Y por la media
        hover_data={"index_partido": True, "tipo": False},
        labels={
            "indice": "Índice de Intervención Arbitral",
            "arbitro": "Árbitro",
            "tipo": "Leyenda"
        },
        title="Índice de Intervención Arbitral: Partidos vs. Media por Árbitro"
    )

    return fig

# Las funciones de las métricas para el .apply 
def goles_minuto(fila):
    if fila["minutos_jugados"] == 0:
        return 0
    return fila["goles"]/fila["minutos_jugados"]

def goles_asistencias_minuto(fila):
    if fila["minutos_jugados"] == 0:
        return 0
    return (fila["goles"] + fila["asistencias"])/fila["minutos_jugados"]

def asistencias_minuto(fila):
    if fila["minutos_jugados"] == 0:
        return 0
    return fila["asistencias"]/fila["minutos_jugados"]

def goles_concedidos_minuto(fila):
    if fila["minutos_jugados"] == 0:
        return 0
    return fila["goles_concedidos"]/fila["minutos_jugados"]

def tarjetas_amarillas_minuto(fila):
    if fila["minutos_jugados"] == 0:
        return 0
    return fila["tarjetas_amarillas"]/fila["minutos_jugados"]

def tarjetas_rojas_minuto(fila):
    if fila["minutos_jugados"] == 0:
        return 0
    return fila["tarjetas_rojas"]/fila["minutos_jugados"]

def agregado(fila): #Es una mierda y hay que mejorarlo
    if fila["minutos_jugados"] == 0:
        return 0
    return (fila["goles"]*2 + fila["asistencias"]*1.5 - fila["goles_concedidos"] - fila["tarjetas_amarillas"] - fila["tarjetas_rojas"]*2)/fila["minutos_jugados"]

def metricas(df: pd.DataFrame, func: list[function]):
    """
    Añade al df las columnas con las métricas pedidas.
    Recibe:
        - df: el dataframe con los datos
        - func: la lista de funciones para calcular las métricas
    Retorna:
        - El df con las métricas calculadas
    """
    for f in func:
        df[f.__name__] = df.apply(f, axis=1)
    return df

def analisis1():
    st.title("Analisis 1")
    """
    Análisis 1. Ventanas de Partidos
    """

    """
    Grafico de barras de los eventos de un partido
    """
    #creamos las cajitas para seleccionar las selecciones del partido
    opc_equipos = list(partidos["seleccion_local"].unique())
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
    opc_rondas = ["Todas"] + list(partidos["ronda"].unique())
    opc_eventos = ["Todos"] + list(eventos["tipo_evento"].unique())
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
    selec_team = st.selectbox("Seleccione una selección del mundial: ", options=opc_equipos)

    #Creamos y mostramos la figura
    fig3 = circular_eventos(eventos, selec_team)
    st.plotly_chart(
        fig3,
        width="stretch",
        key="Grafico circular de eventos",
        on_select="rerun",
    )

def analisis2():
    st.title("Analisis 2")
    
    """
    Análisis 2. Rendimiento de jugadores clave
    """
    """
    Gráfico de Dispersión valor de mercado vs calificación media
    """
    #creamos las cajitas y el slider para los filtros y el color
    opc_equipos = list(partidos["seleccion_local"].unique())
    opc_posicion = ["Todos"] + list(jugadores["posicion"].unique())
    filtros = [
        st.selectbox("Selección del mundial: ", options=["Todos"] + opc_equipos),
        st.slider("Mínimos partidos jugados: ", min_value=0, max_value=max(jugadores["partidos_jugados"])),
        st.selectbox("Posición: ", options=opc_posicion)
    ]
    color = st.selectbox("Color: ", options=jugadores.columns[1:])

    #creamos y mostramos la figura
    fig4 = dispersion_jugadores(jugadores, filtros, color)
    st.plotly_chart(
        fig4,
        width="stretch",
        key="Grafico de dispersion de jugadores",
        on_select="rerun"
    )

    """
    Gráfico de barras de los top15 y métricas
    """
    #calculamos las méticas
    func = [goles_minuto, goles_asistencias_minuto, asistencias_minuto, goles_concedidos_minuto, tarjetas_amarillas_minuto, tarjetas_rojas_minuto, agregado]
    jugadores_metricas = metricas(jugadores, func)
    jugadores_metricas['pos_valor_mercado'] = jugadores_metricas['valor_mercado'].rank(ascending=False, method='min')

    #añadimos la manera de decidir que métrica se representa
    metrica = st.selectbox("Métrica a comparar: ", options=jugadores_metricas.columns[5:])

    #creamos y mostramos la figura
    fig5 = barras_top15(jugadores_metricas, metrica)
    st.plotly_chart(
        fig5,
        width="stretch",
        key="Grafico de barras del top 15",
        on_select="rerun",
    )
    """
    Gráfico de burbujas que relaciona minutos jugados, calificación media y valor de mercado
    """
    #creamos las cajitas para seleccionar
    bubble = st.selectbox("Tamaño de las burbújas: ", options=["valor_mercado", "calificacion_media", "minutos_jugados"])
    filtro = [
        st.selectbox("Seleccion: ", options=["Todos"] + opc_equipos), 
        st.selectbox("Posicion", options=["Todas"] + opc_posicion)
        ]

    #creamos y mostramos la figura
    fig6 = burbujas_jugadores(jugadores, bubble, filtro)
    st.plotly_chart(
        fig6,
        width="stretch",
        key="Grafico de burbujas jugadores",
        on_select="rerun",
    )

def analisis3():
    st.title("Analisis 3")
    """
    Análisis 3. Impacto Arbitral
    """
    """
    Gráfico de cajas de la suma de las tarjetas (rojas cuentan doble) por partido asociados por ronda
    """
    #creamos y mostramos la figura
    fig7 = cajas_tarjetas(partidos, eventos)
    st.plotly_chart(
        fig7,
        width="stretch",
        key="Grafico de cajas de tarjetas",
        on_select="rerun",
    )
    """
    Gráfico del índice arbritral
    """
    #creamos las cajitas para elegir filtros
    opc_equipos = list(partidos["seleccion_local"].unique())
    opc_rondas = ["Todas"] + list(partidos["ronda"].unique())
    filtro = [
        st.selectbox("Seleccion: ", options=["Todas"] + opc_equipos),
        st.selectbox("Ronda: ", options=["Todas"] + opc_rondas)
    ]
    #creamos y mostramos la figura
    fig8 = dispersion_arbitros(partidos, eventos, filtro)
    st.plotly_chart(
        fig8,
        width="stretch",
        key="Grafico del índice arbitral"
    )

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

    #creamos las páginas de streamlit
    analisis_1 = st.Page(analisis1, title="Análisis 1", default=True)
    analisis_2 = st.Page(analisis2, title="Análisis 2")
    analisis_3 = st.Page(analisis3, title="Análisis 3")

    #creamos el menú de navegación
    pg = st.navigation({"Análisis": [analisis_1, analisis_2, analisis_3]})

    #runeamos la página
    pg.run()