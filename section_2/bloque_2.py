import pandas as pd
import plotly.express as px
import streamlit as st

def barras_partido(df: pd.DataFrame, index_partido: int):
    """
    Crea un gráfico de barras que muestra para un partido los eventos que suceden en el mismo.
    
    Recibe:
        - df: el df de eventos
        - index_partido: el índice del partido que se va a evaluar
    """
    #primero sacamos del df los eventos del partido que nos importa
    df = df[df['index_partido']==index_partido].copy()
    df["altura"] = 1
    
    fig = px.bar(
        df, 
        orientation='v',
        x="minuto_evento", 
        y="altura",
        color="tipo_evento",
        barmode="group",
        hover_data={"nombre_jugador": True, "minuto_evento": True, "tipo_evento": False, "altura": False},
    )
    return fig

if __name__=='__main__':
    #cargamos los dataframes creados en el bloque anterior
    partidos = pd.read_excel(r'datasets_preparados\eventosWC26.xlsx')
    jugadores = pd.read_excel(r'datasets_preparados\jugadoresWC26.xlsx')
    eventos = pd.read_excel(r'datasets_preparados\eventosWC26.xlsx')

    #Preparamos la página web de streamlit
    st.set_page_config(
        page_title="Análisis mundial",
        layout="wide"
    )
    #Análisis 1
    fig1 = barras_partido(eventos, 5)
    event = st.plotly_chart(fig1,
                            width="stretch",
                            key="Línea temporal del partido",
                            on_select="rerun",
                            selection_mode=("points","box")
                            )