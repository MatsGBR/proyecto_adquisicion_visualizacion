from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.graph_objects import Figure
from plotly.subplots import make_subplots

#Carpeta con los datos (relativa al script, para poder ejecutarlo desde cualquier sitio)
RUTA_DATOS = Path(__file__).parent.parent / "datasets_preparados"

#Tramos de 15 minutos del mapa de calor. El añadido de cada parte figura como minuto 45 o 90
LIMITES_TRAMOS = [-1, 15, 30, 45, 60, 75, 90, 105, 120]
TRAMOS = ["0-15", "16-30", "31-45", "46-60", "61-75", "76-90", "91-105", "106-120"]
TRAMO_PENALTIS = "Tanda"
EVENTOS_TANDA = ["Penalty Shootout Goal", "Penalty Shootout Miss"]

#Métricas por minuto: nombre de la columna -> estadísticas que suma
METRICAS = {
    "goles_minuto": ["goles"],
    "goles_asistencias_minuto": ["goles", "asistencias"],
    "asistencias_minuto": ["asistencias"],
    "goles_concedidos_minuto": ["goles_concedidos"],
    "tarjetas_amarillas_minuto": ["tarjetas_amarillas"],
    "tarjetas_rojas_minuto": ["tarjetas_rojas"],
}

#Peso de cada métrica en la agregada: lo que ayuda al equipo suma y lo que le perjudica resta
PESOS_AGREGADO = {
    "goles_minuto": 1,
    "goles_asistencias_minuto": 1,
    "asistencias_minuto": 0.5,
    "goles_concedidos_minuto": -1,
    "tarjetas_amarillas_minuto": -1,
    "tarjetas_rojas_minuto": -2,
}

#Métricas en las que el mejor jugador es el que tiene el valor más bajo
MENOR_ES_MEJOR = ["goles_concedidos_minuto", "tarjetas_amarillas_minuto", "tarjetas_rojas_minuto"]

NOMBRES_METRICAS = {
    "goles_minuto": "Goles / minuto",
    "goles_asistencias_minuto": "Goles + asistencias / minuto",
    "asistencias_minuto": "Asistencias / minuto",
    "goles_concedidos_minuto": "Goles concedidos / minuto (porteros)",
    "tarjetas_amarillas_minuto": "Tarjetas amarillas / minuto",
    "tarjetas_rojas_minuto": "Tarjetas rojas / minuto",
    "agregado": "Métrica agregada",
}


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
    df = df[["minuto_evento", "tipo_evento", "index_partido"]].copy()
    df["ronda"] = df["index_partido"].map(round_map)

    #aplicamos los filtros seleccionados
    if filter_event != "Todos":
        df = df[df["tipo_evento"] == filter_event]

    if filter_round != "Todas":
        df = df[df["ronda"] == filter_round]

    #agrupamos los minutos en tramos de 15; los penaltis de la tanda van en una columna aparte
    df["tramo"] = pd.cut(df["minuto_evento"], bins=LIMITES_TRAMOS, labels=TRAMOS).astype(object)
    df.loc[df["tipo_evento"].isin(EVENTOS_TANDA), "tramo"] = TRAMO_PENALTIS

    #contamos los eventos de cada tipo en cada tramo, incluyendo los tramos sin eventos
    conteo = pd.crosstab(df["tipo_evento"], df["tramo"]).reindex(columns=TRAMOS + [TRAMO_PENALTIS], fill_value=0)

    #Creamos la figura
    fig = px.imshow(
        conteo,
        text_auto=True,
        aspect="auto",
        color_continuous_scale="Viridis",
        labels={"x": "Minuto de partido", "y": "Tipo de evento", "color": "Nº de eventos"},
        title=f"Eventos por tramo de 15 minutos (evento: {filter_event}, ronda: {filter_round})",
    )
    fig.update_xaxes(type="category")

    return fig

def circular_eventos(df: pd.DataFrame, df_partidos: pd.DataFrame, seleccion: str) -> Figure:
    """
    Crea dos gráficos circulares con los eventos de los partidos de una selección:
    a favor (los de la propia selección) y en contra (los de sus rivales).
    Recibe:
        - df: el df de eventos
        - df_partidos: el df de partidos
        - seleccion: seleccion del cual queremos representar los datos
    Retorna:
        - fig: figura de plotly con los dos gráficos circulares
    """
    #primero nos quedamos con los eventos de los partidos que ha jugado la selección
    jugados = df_partidos[(df_partidos["seleccion_local"] == seleccion) | (df_partidos["seleccion_visitante"] == seleccion)]
    df = df[df["index_partido"].isin(jugados["index_partido"])]

    #separamos los eventos propios de los de los rivales
    propios = df["seleccion_evento"] == seleccion
    grupos = {"A favor": df[propios], "En contra": df[~propios]}

    #cada tipo de evento tiene el mismo color en ambos gráficos
    tipos = sorted(df["tipo_evento"].unique())
    colores = dict(zip(tipos, px.colors.qualitative.Plotly))

    #creamos la figura
    fig = make_subplots(
        rows=1,
        cols=2,
        specs=[[{"type": "domain"}, {"type": "domain"}]],
        subplot_titles=[f"A favor: eventos de {seleccion} ({len(grupos['A favor'])})",
                        f"En contra: eventos de sus rivales ({len(grupos['En contra'])})"]
    )
    for col, (nombre, grupo) in enumerate(grupos.items(), start=1):
        conteo = grupo["tipo_evento"].value_counts()
        fig.add_trace(
            go.Pie(
                labels=conteo.index,
                values=conteo.values,
                name=nombre,
                hole=0.4,
                textinfo="value+percent",
                marker_colors=[colores[tipo] for tipo in conteo.index]
            ),
            row=1,
            col=col
        )
    fig.update_layout(title=f"Eventos a favor y en contra de {seleccion}", margin_t=110)

    return fig

def dispersion_jugadores(df: pd.DataFrame, filter: list[str], color) -> Figure:
    """
    Crea un gráfico de dispersión que enfrenta el valor de mercado con la calificacion
    media de los jugadores que hayan jugado más de 180 minutos.
    Recibe:
        - df: los datos a representar
        - filter: una lista de tres elementos indicando si se quiere filtrar por alguna 
        posicion, seleccion o nº de partidos jugados.
        - color: columna según la que se colorean los puntos.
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

    #calculamos la correlación de Pearson (hacen falta al menos 3 jugadores con valores distintos)
    x, y = df["valor_mercado"], df["calificacion_media"]
    hay_correlacion = len(df) >= 3 and x.nunique() > 1 and y.nunique() > 1
    texto = f"correlación r = {x.corr(y):.2f}" if hay_correlacion else "sin datos suficientes para la correlación"

    #mostramos el nombre de los jugadores que más destacan en cada variable; el resto, al pasar el ratón
    destacados = df.index.isin(df.nlargest(4, "valor_mercado").index.union(df.nlargest(3, "calificacion_media").index))
    df = df.assign(etiqueta=df["nombre_jugador"].where(destacados, ""))

    #creamos la figura
    fig = px.scatter(
        data_frame=df,
        x="valor_mercado",
        y="calificacion_media",
        color=color,
        text="etiqueta",
        hover_name="nombre_jugador",
        hover_data={"etiqueta": False, "seleccion_nacional": True, "posicion": True, "minutos_jugados": True},
        labels={"valor_mercado": "Valor de mercado (M€)", "calificacion_media": "Calificación media"},
        title=f"Valor de mercado y calificación media ({len(df)} jugadores): {texto}"
    )
    fig.update_traces(textposition="top center", cliponaxis=False)

    #añadimos la recta de tendencia
    if hay_correlacion:
        pendiente, ordenada = np.polyfit(x, y, 1)
        extremos = np.array([x.min(), x.max()])
        fig.add_trace(go.Scatter(x=extremos, y=pendiente * extremos + ordenada, mode="lines",
                                 name="Tendencia", line={"dash": "dash", "color": "gray"}))

    return fig

def barras_top15(df: pd.DataFrame, metrica: str, minutos_minimos: int) -> Figure:
    """
    Crea un gráfico de barras de los 15 mejores jugadores en la métrica indicada, junto a
    su puesto en el ranking de valor de mercado. En las métricas de MENOR_ES_MEJOR los mejores
    son los de valor más bajo. Los empates se deshacen a favor de quien ha jugado más minutos.
    Recibe:
        - df: el dataframe con los datos a representar
        - metrica: la métrica que se quiere estudiar
        - minutos_minimos: minutos que hay que haber jugado para entrar en el ranking
    Retorna:
        - fig: la figura de plotly del gráfico de barras
    """
    df = df[df["minutos_jugados"] >= max(minutos_minimos, 1)]
    if metrica == "goles_concedidos_minuto": #sólo tiene sentido para los porteros
        df = df[df["posicion"] == "Portero"]

    #cogemos los 15 mejores, del primero al último
    df = df.sort_values(by=[metrica, "minutos_jugados"], ascending=[metrica in MENOR_ES_MEJOR, False]).head(15)
    df = df.assign(
        jugador=[f"{n}. {nombre} ({sel})" for n, (nombre, sel)
                 in enumerate(zip(df["nombre_jugador"], df["seleccion_nacional"]), start=1)],
        ranking_valor=df["pos_valor_mercado"].astype(int).astype(str) + "º en valor"
    )

    #si todos tienen la métrica a 0 (jugadores sin tarjetas) las barras no se verían: mostramos sus minutos
    titulo = f"Top 15 - {NOMBRES_METRICAS[metrica]} (mínimo {minutos_minimos} minutos)"
    eje = metrica
    if metrica in MENOR_ES_MEJOR:
        titulo += ": mejores los valores más bajos"
        if df[metrica].eq(0).all():
            eje = "minutos_jugados"
            titulo = f"Top 15 - {NOMBRES_METRICAS[metrica]}: jugadores a 0 con más minutos"

    #creamos el gráfico
    fig = px.bar(
        data_frame=df,
        orientation="h",
        x=eje,
        y="jugador",
        hover_data=["minutos_jugados", "goles", "asistencias", "goles_concedidos",
                    "tarjetas_amarillas", "tarjetas_rojas", "valor_mercado", metrica],
        text="ranking_valor",
        labels={**NOMBRES_METRICAS, "minutos_jugados": "Minutos jugados", "jugador": ""},
        title=titulo
    )
    fig.update_traces(textposition="outside", textfont_size=12, cliponaxis=False)
    if df[eje].max() > 0: #dejamos hueco a la derecha para el texto
        fig.update_xaxes(range=[0, df[eje].max() * 1.15])
    fig.update_yaxes(autorange="reversed", dtick=1) #el mejor arriba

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
    #Quitamos los jugadores que no han jugado y aplicamos los filtros
    df = df[df["minutos_jugados"] > 0]
    if filter[0] != "Todos":
        df = df[df["seleccion_nacional"] == filter[0]]
    if filter[1] != "Todas":
        df = df[df["posicion"] == filter[1]]

    #definimos los ejes
    axis = ["calificacion_media", "minutos_jugados", "valor_mercado"]
    axis.remove(bubble)

    #añadimos una columna para el color
    df = df.assign(ha_marcado=np.where(df["goles"] > 0, "Sí", "No"))

    #creamos el gráfico
    fig = px.scatter(
        data_frame=df,
        x=axis[0],
        y=axis[1],
        size=bubble,
        color="ha_marcado",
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
    df_partidos = df_partidos.copy()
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
        labels={"ronda": "Ronda", "suma_tarjetas": "Tarjetas por partido"},
        title="Tarjetas por partido (amarillas y rojas) según la ronda",
        hover_data={"seleccion_local": True, "seleccion_visitante": True}
    )

    return fig

def dispersion_arbitros(df_partidos: pd.DataFrame, df_eventos: pd.DataFrame, filtro: list[str]) -> Figure:
    """
    Define un “Índice de Invervención Arbitral". Y crea un gráfico de dispersión que representa 
    para cada árbitro (eje Y) el valor en sus partidos arbitrados (eje X) y la media del índice. 
    """
    #aplicamos los filtros primero
    df_partidos = df_partidos.copy()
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
    df_partidos["partido"] = df_partidos["seleccion_local"] + " - " + df_partidos["seleccion_visitante"]
    df_matches = df_partidos[["arbitro_partido", "indice_intervencion", "partido"]].rename(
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
    df_medias["partido"] = "Media"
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
        category_orders={"arbitro_partido": orden_arbitros[::-1]}, # Ordena el eje Y por la media, con los más severos arriba
        hover_data={"partido": True, "tipo": False},
        labels={
            "indice": "Índice de Intervención Arbitral",
            "arbitro_partido": "Árbitro",
            "tipo": "Leyenda"
        },
        title="Índice de Intervención Arbitral: Partidos vs. Media por Árbitro",
        height=max(400, 22 * len(orden_arbitros)) #para que quepan los nombres de todos los árbitros
    )

    return fig

def metricas(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula las métricas por minuto, la métrica agregada (suma ponderada de todas ellas)
    y el ranking de valor de mercado. Los jugadores sin minutos tienen las métricas a 0.
    Recibe:
        - df: el dataframe de jugadores
    Retorna:
        - Un nuevo df con las métricas calculadas
    """
    df = df.copy()
    minutos = df["minutos_jugados"].replace(0, np.nan)
    for nombre, estadisticas in METRICAS.items():
        df[nombre] = (df[estadisticas].sum(axis=1) / minutos).fillna(0)

    df["agregado"] = sum(peso * df[nombre] for nombre, peso in PESOS_AGREGADO.items())
    df["pos_valor_mercado"] = df["valor_mercado"].rank(ascending=False, method="min")

    return df

def nombre_partido(index_partido: int) -> str:
    """
    Devuelve el texto con el que se muestra un partido en el selector.
    """
    p = partidos.set_index("index_partido").loc[index_partido]
    return f"{p['seleccion_local']} {p['marcador_local']}-{p['marcador_visitante']} {p['seleccion_visitante']} ({p['ronda'].strip()})"

def analisis1():
    st.title("Analisis 1")
    """
    Análisis 1. Ventanas de Partidos
    """

    """
    Grafico de barras de los eventos de un partido
    """
    #un único selector con los partidos que se han jugado
    idx = st.selectbox("Selecciona un partido: ", options=list(partidos["index_partido"]), format_func=nombre_partido)
    partido = partidos[partidos["index_partido"] == idx].iloc[0]

    #creamos y mostramos la figura
    fig1 = barras_partido(eventos, idx, [partido["seleccion_local"], partido["seleccion_visitante"]])
    st.plotly_chart(
        fig1,
        width="stretch",
        key="Línea temporal del partido",
        on_select="rerun",
        selection_mode=("points","box")
    )

    """
    Mapa de calor que muestra la densidad de eventos a lo largo del tiempo de partido
    """
    #Como en el df de eventos no se encuentra la fase del torneo creamos un df que mapea el índice del partido a la fase
    round_map = partidos.set_index("index_partido")["ronda"]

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
    Gráficos circulares con los eventos a favor y en contra de una selección
    """
    #Creamos la cajita para seleccionar la selección
    opc_equipos = sorted(partidos["seleccion_local"].unique())
    selec_team = st.selectbox("Seleccione una selección del mundial: ", options=opc_equipos)

    #Creamos y mostramos la figura
    fig3 = circular_eventos(eventos, partidos, selec_team)
    st.plotly_chart(
        fig3,
        width="stretch",
        key="Grafico circular de eventos",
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
        st.slider("Mínimos partidos jugados: ", min_value=0, max_value=int(jugadores["partidos_jugados"].max())),
        st.selectbox("Posición: ", options=opc_posicion)
    ]
    color = st.selectbox("Color: ", options=["posicion", "seleccion_nacional", "partidos_jugados", "minutos_jugados", "goles"])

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
    #calculamos las métricas
    jugadores_metricas = metricas(jugadores)

    #añadimos la manera de decidir qué métrica se representa y los minutos mínimos para entrar en el ranking
    metrica = st.selectbox("Métrica a comparar: ", 
                           options=list(NOMBRES_METRICAS), 
                           index=len(NOMBRES_METRICAS) - 1, 
                           format_func=NOMBRES_METRICAS.get,
                           )
    
    minutos_minimos = st.slider("Minutos mínimos jugados: ", min_value=90, max_value=450, value=180, step=30)

    #creamos y mostramos la figura
    fig5 = barras_top15(jugadores_metricas, metrica, minutos_minimos)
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
    bubble = st.selectbox("Tamaño de las burbujas: ", options=["valor_mercado", "calificacion_media", "minutos_jugados"])
    filtro = [
        st.selectbox("Seleccion: ", options=["Todos"] + opc_equipos), 
        st.selectbox("Posicion", options=["Todas"] + list(jugadores["posicion"].unique()))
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
    Gráfico de cajas del número de tarjetas (amarillas y rojas) por partido, agrupado por ronda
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
    Gráfico del índice arbitral
    """
    #creamos las cajitas para elegir filtros
    opc_equipos = list(partidos["seleccion_local"].unique())
    opc_rondas = ["Todas"] + list(partidos["ronda"].unique())
    filtro = [
        st.selectbox("Seleccion: ", options=["Todas"] + opc_equipos),
        st.selectbox("Ronda: ", options=opc_rondas)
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
    partidos = pd.read_excel(RUTA_DATOS / "partidosWC26.xlsx")
    jugadores = pd.read_excel(RUTA_DATOS / "jugadoresWC26.xlsx")
    eventos = pd.read_excel(RUTA_DATOS / "eventosWC26.xlsx")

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

    #ejecutamos la página
    pg.run()