import pandas as pd
import plotly.express as px
import streamlit as st

partidos = pd.read_excel(r'../datasets_preparados/partidosWC26.xlsx')
jugadores = pd.read_excel(r'../datasets_preparados/jugadoresWC26.xlsx')
eventos = pd.read_excel(r'../datasets_preparados/eventosWC26.xlsx')