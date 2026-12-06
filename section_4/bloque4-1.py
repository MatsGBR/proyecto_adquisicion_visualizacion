"""
Bloque 4 - Enriquecimiento de datos vía API y visualizaciones.

Parte A · api-football.com (ejercicios 2, 3 y 4)
  3) Partiendo de un Excel con nombres de jugadores (jugadoresWC2026.xlsx),
     consulta la API para obtener fecha de nacimiento, altura y peso de cada uno
     y los añade al mismo DataFrame como fecha_nacimiento, altura_jugador y
     peso_jugador ("No disponible" si la API no tiene el dato o no se encuentra
     al jugador).
     Estrategia para no superar las 100 llamadas/día del plan gratuito:
       a) Descarga masiva: /players?league=1&season=2026 devuelve todos los
          jugadores del Mundial, 20 por página (~60 llamadas para ~1.250
          jugadores), en lugar de una llamada por jugador.
       b) Emparejamiento local de nombres (sin acentos, abreviaturas tipo
          "L. Yamal", similitud de texto y selección del jugador).
       c) Solo los jugadores que siguen sin emparejar se buscan uno a uno en
          /players/profiles, con las llamadas que queden ese día.
       d) Cada respuesta se guarda en disco (cache_api_football/): volver a
          ejecutar no gasta llamadas y, si se agota el cupo, al día siguiente
          continúa donde se quedó.
  4) Distribución de los meses de nacimiento (efecto de la edad relativa).

Parte B · OpenStreetMap (ejercicios 5, 6 y 7)
  6) Partiendo de un Excel con nombres de estadios (partidosWC26.xlsx), consulta
     Nominatim (servicio de búsqueda de OpenStreetMap) para obtener latitud y
     longitud. Se guardan en coordenadas_estadios.csv.
  7) Mapa de Norteamérica con una burbuja por estadio: tamaño = partidos
     jugados, color = goles marcados, con selector de ronda.

Uso:
    # 1) Extracción por línea de comandos (requiere la clave de api-football)
    export API_FOOTBALL_KEY="tu_clave"      # Windows: set API_FOOTBALL_KEY=tu_clave
    python section_4/bloque4.py
    python section_4/bloque4.py --jugadores otro_fichero.xlsx --max-llamadas 50

    # 2) Dashboard
    streamlit run section_4/bloque4.py

La clave también puede guardarse en section_4/api_key.txt (añadir al .gitignore).
"""

import argparse
import calendar
import json
import os
import re
import time
import unicodedata
from collections import Counter
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
from streamlit import logger as st_logger

if not st.runtime.exists():
    # Con `python bloque4.py` no hay servidor de Streamlit: se ocultan sus avisos.
    st_logger.set_log_level("error")

# ===========================================================================
# Configuración
# ===========================================================================
CARPETA_PADRE = Path(__file__).resolve().parent.parent
CARPETA_B4 = CARPETA_PADRE / "section_4"
CARPETA_DATOS = CARPETA_PADRE / "datasets_preparados"

RUTA_PARTIDOS = CARPETA_DATOS / "partidosWC26.xlsx"
RUTA_JUGADORES = CARPETA_DATOS / "jugadoresWC2026.xlsx"
# Salida en un fichero aparte para no alterar la entrada del Cuadro de Mando (Bloque 3)
RUTA_JUGADORES_API = CARPETA_DATOS / "jugadoresWC2026_api.xlsx"
RUTA_CSV = CARPETA_B4 / "coordenadas_estadios.csv"
RUTA_LOG_EMPAREJAMIENTO = CARPETA_B4 / "log_emparejamiento_jugadores.csv"
CARPETA_CACHE = CARPETA_B4 / "cache_api_football"
RUTA_CLAVE = CARPETA_B4 / "api_key.txt"

# --- api-football ---
URL_API_FOOTBALL = "https://v3.football.api-sports.io"
LIGA_MUNDIAL = 1          # id de la Copa del Mundo en api-football
TEMPORADA = 2026
MAX_LLAMADAS_DIA = 100    # plan gratuito
NO_DISPONIBLE = "No disponible"

# --- OpenStreetMap / Nominatim ---
# Nominatim exige un User-Agent identificativo y como máximo 1 petición/segundo.
HEADERS = {"User-Agent": "clase-imat-adquisicion/1.0 (docencia, Comillas ICAI)"}
sesion = requests.Session()
sesion.headers.update(HEADERS)
URL_MAPS = "https://nominatim.openstreetmap.org/search"

OPCION_TODAS = "Todo el torneo"
OPCION_TODOS = "Todos"

# Orden lógico de las rondas. Se identifican con expresiones regulares para no
# depender de la grafía exacta usada en el Bloque 1 ("16avos", "Dieciseisavos",
# "Octavos de final", "Semifinal", "Tercer puesto"...).
PATRONES_RONDA = [
    (r"grupo", 0),
    (r"16|dieciseis|diecis[eé]isavos|32", 1),
    (r"octavo|8vos|8avos", 2),
    (r"tercer|3er|3º", 5),  # antes que "cuarto": "Tercer y cuarto puesto"
    (r"cuarto", 3),
    (r"semi", 4),
    (r"final", 6),  # al final: "semifinal" y "octavos de final" ya han coincidido antes
]

MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


# ===========================================================================
# PARTE A · api-football.com
# ===========================================================================
class CupoAgotado(Exception):
    """Se ha alcanzado el límite de llamadas a la API para esta ejecución o día."""


class ClienteApiFootball:
    """
    Cliente mínimo de api-football v3 con:
      - caché en disco de cada respuesta (clave = endpoint + parámetros),
      - contador de llamadas reales y tope configurable,
      - respeto del límite por minuto leyendo las cabeceras de la API.
    """

    def __init__(self, clave: str | None, max_llamadas: int = MAX_LLAMADAS_DIA,
                 carpeta_cache: Path = CARPETA_CACHE):
        self.clave = clave
        self.max_llamadas = max_llamadas
        self.llamadas = 0
        self.restantes_dia = None
        self.carpeta_cache = carpeta_cache
        self.carpeta_cache.mkdir(parents=True, exist_ok=True)
        self.sesion = requests.Session()
        if clave:
            self.sesion.headers.update({"x-apisports-key": clave})

    def _ruta_cache(self, endpoint: str, params: dict) -> Path:
        partes = [endpoint.strip("/").replace("/", "-")]
        partes += [f"{k}={params[k]}" for k in sorted(params)]
        nombre = re.sub(r"[^A-Za-z0-9=_.-]", "_", "__".join(partes))
        return self.carpeta_cache / f"{nombre}.json"

    def get(self, endpoint: str, params: dict) -> dict:
        """Devuelve el JSON de la API (desde caché si ya se consultó antes)."""
        ruta = self._ruta_cache(endpoint, params)
        if ruta.is_file():
            return json.loads(ruta.read_text(encoding="utf-8"))

        if not self.clave:
            raise CupoAgotado("No hay clave de api-football (API_FOOTBALL_KEY).")
        if self.llamadas >= self.max_llamadas or self.restantes_dia == 0:
            raise CupoAgotado(f"Límite de llamadas alcanzado ({self.llamadas}).")

        for intento in range(2):
            r = self.sesion.get(f"{URL_API_FOOTBALL}/{endpoint.strip('/')}",
                                params=params, timeout=20)
            self.llamadas += 1
            self._leer_cabeceras(r)

            if r.status_code == 429 and intento == 0:
                print("Límite por minuto alcanzado; esperando 61 s...")
                time.sleep(61)
                continue
            r.raise_for_status()
            datos = r.json()

            errores = datos.get("errors")
            if errores:
                texto = json.dumps(errores, ensure_ascii=False)
                if "rateLimit" in texto and intento == 0:
                    print("Límite por minuto alcanzado; esperando 61 s...")
                    time.sleep(61)
                    continue
                if "requests" in texto.lower() and "limit" in texto.lower():
                    raise CupoAgotado(f"Cupo diario agotado: {texto}")
                # Error de parámetros o de plan: no se guarda en caché
                raise ValueError(f"Error de la API en {endpoint} {params}: {texto}")

            ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
            return datos

        raise CupoAgotado("La API sigue devolviendo límite por minuto.")

    def _leer_cabeceras(self, r: requests.Response) -> None:
        """Actualiza el cupo diario restante y espera si se agota el cupo por minuto."""
        cab = {k.lower(): v for k, v in r.headers.items()}
        if "x-ratelimit-requests-remaining" in cab:
            try:
                self.restantes_dia = int(cab["x-ratelimit-requests-remaining"])
            except ValueError:
                pass
        restantes_min = cab.get("x-ratelimit-remaining")
        if restantes_min is not None and restantes_min.isdigit() and int(restantes_min) <= 1:
            print("Cupo por minuto casi agotado; esperando 61 s...")
            time.sleep(61)


def leer_clave() -> str | None:
    """Lee la clave de la variable de entorno API_FOOTBALL_KEY o de api_key.txt."""
    clave = os.environ.get("API_FOOTBALL_KEY")
    if not clave and RUTA_CLAVE.is_file():
        clave = RUTA_CLAVE.read_text(encoding="utf-8").strip()
    return clave or None


# ---------------------------------------------------------------------------
# Normalización y emparejamiento de nombres
# ---------------------------------------------------------------------------
def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos ni signos: 'Vinícius Júnior' -> 'vinicius junior'."""
    texto = unicodedata.normalize("NFKD", str(texto))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^a-z0-9 ]", " ", texto.lower())
    return re.sub(r"\s+", " ", texto).strip()


def ficha_api(item: dict) -> dict:
    """Extrae de un elemento de la respuesta de la API lo necesario para emparejar."""
    p = item["player"]
    nombre = normalizar(p.get("name") or "")
    nombre_pila = normalizar(p.get("firstname") or "")
    apellidos = normalizar(p.get("lastname") or "")
    completo = f"{nombre_pila} {apellidos}".strip()

    claves = {nombre, completo}
    if nombre_pila and apellidos:
        n1, ap = nombre_pila.split(), apellidos.split()
        claves |= {f"{n1[0]} {ap[0]}", f"{n1[0]} {ap[-1]}"}
    claves.discard("")

    equipos = {s["team"]["name"] for s in item.get("statistics", []) if s.get("team")}
    return {
        "id": p.get("id"),
        "nombre_api": p.get("name"),
        "claves": claves,
        "tokens": set(f"{nombre} {completo}".split()),
        "nombre": nombre,
        "completo": completo,
        "equipos": equipos,
        "nacionalidad": p.get("nationality"),
        "fecha": (p.get("birth") or {}).get("date"),
        "altura": p.get("height"),
        "peso": p.get("weight"),
    }


def puntuacion(nombre: str, ficha: dict) -> float:
    """Similitud entre un nombre normalizado y una ficha de la API (0 a 1)."""
    tokens = nombre.split()
    contenido = sum(t in ficha["tokens"] for t in tokens) / len(tokens) if tokens else 0
    # 'L. Yamal' en la API frente a 'Lamine Yamal' en nuestros datos
    abreviado = f"{tokens[0][0]} {' '.join(tokens[1:])}" if len(tokens) > 1 else nombre
    return max(
        contenido if len(tokens) > 1 else 0,
        1.0 if abreviado == ficha["nombre"] else 0,
        SequenceMatcher(None, nombre, ficha["nombre"]).ratio(),
        SequenceMatcher(None, nombre, ficha["completo"]).ratio(),
    )


def mejor_candidato(nombre: str, candidatos: list[dict], umbral: float) -> tuple[dict | None, float]:
    """Mejor ficha si supera el umbral y se distingue claramente de la segunda."""
    if not candidatos:
        return None, 0.0
    puntuados = sorted(((puntuacion(nombre, c), c) for c in candidatos),
                       key=lambda x: x[0], reverse=True)
    mejor, ficha = puntuados[0]
    segunda = puntuados[1][0] if len(puntuados) > 1 else 0.0
    if mejor >= umbral and (mejor - segunda >= 0.05 or segunda < umbral):
        return ficha, mejor
    return None, mejor


def emparejar(nombres: list[str], selecciones: list, fichas: list[dict]) -> tuple[dict, dict]:
    """
    Empareja cada jugador (por posición en la lista) con una ficha de la API.
    Devuelve ({posicion: (ficha, metodo, puntuacion)}, {seleccion: equipo_api}).
      1) Coincidencia exacta y única de alguna clave de nombre.
      2) Se deduce qué equipo de la API corresponde a cada selección (por mayoría
         entre los emparejados en el paso 1): así no hace falta traducir
         'Alemania' -> 'Germany' a mano.
      3) Similitud de texto, restringida a la selección del jugador si se conoce.
    """
    indice = {}
    for f in fichas:
        for k in f["claves"]:
            indice.setdefault(k, {})[f["id"]] = f

    resultado = {}
    for i, nombre in enumerate(nombres):
        candidatos = indice.get(normalizar(nombre), {})
        if len(candidatos) == 1:
            resultado[i] = (next(iter(candidatos.values())), "exacto", 1.0)

    # Paso 2: selección (en español) -> equipo de la API (en inglés)
    votos = {}
    for i, (ficha, _, _) in resultado.items():
        for eq in ficha["equipos"] or {ficha["nacionalidad"]}:
            votos.setdefault(selecciones[i], Counter())[eq] += 1
    mapa_equipos = {}
    for sel, c in votos.items():
        eq, n_votos = c.most_common(1)[0]
        if n_votos >= 2 and n_votos / sum(c.values()) >= 0.5:
            mapa_equipos[sel] = eq

    # Paso 3: similitud para el resto
    for i, nombre in enumerate(nombres):
        if i in resultado:
            continue
        equipo = mapa_equipos.get(selecciones[i])
        if equipo:
            cands = [f for f in fichas if equipo in f["equipos"] or f["nacionalidad"] == equipo]
            umbral = 0.75
        else:
            cands, umbral = fichas, 0.88
        ficha, punt = mejor_candidato(normalizar(nombre), cands, umbral)
        if ficha:
            resultado[i] = (ficha, "similitud", round(punt, 3))

    return resultado, mapa_equipos


# ---------------------------------------------------------------------------
# Extracción
# ---------------------------------------------------------------------------
def descargar_plantillas_mundial(cliente: ClienteApiFootball) -> list[dict]:
    """
    Descarga paginada de /players?league=1&season=2026 (20 jugadores por página).
    Se detiene sin error si se agota el cupo: lo ya descargado queda en caché.
    """
    fichas, pagina, total = [], 1, 1
    while pagina <= total:
        try:
            datos = cliente.get("players", {"league": LIGA_MUNDIAL, "season": TEMPORADA,
                                            "page": pagina})
        except CupoAgotado as e:
            print(f"Descarga masiva detenida en la página {pagina}/{total}: {e}")
            break
        except (ValueError, requests.RequestException) as e:
            print(f"No se pudo usar la descarga masiva ({e}); se buscará jugador a jugador.")
            break
        total = datos.get("paging", {}).get("total", 1) or 1
        fichas += [ficha_api(item) for item in datos.get("response", [])]
        pagina += 1
    print(f"Descarga masiva: {len(fichas)} jugadores ({pagina - 1}/{total} páginas).")
    return fichas


def buscar_perfil(cliente: ClienteApiFootball, nombre: str,
                  equipo: str | None) -> tuple[dict | None, float]:
    """
    Busca un jugador en /players/profiles (la API busca por apellido, mín. 3
    caracteres). Se usa el último término del nombre o, si es corto, el más largo.
    """
    tokens = normalizar(nombre).split()
    if not tokens:
        return None, 0.0
    termino = tokens[-1] if len(tokens[-1]) >= 3 else max(tokens, key=len)
    if len(termino) < 3:
        return None, 0.0

    datos = cliente.get("players/profiles", {"search": termino})
    fichas = [ficha_api(item) for item in datos.get("response", [])]
    if equipo:
        misma_seleccion = [f for f in fichas if f["nacionalidad"] == equipo]
        fichas = misma_seleccion or fichas
    return mejor_candidato(normalizar(nombre), fichas, 0.8)


def a_entero(valor) -> int | None:
    """'180 cm' -> 180, '75 kg' -> 75, None -> None."""
    m = re.search(r"\d+", str(valor)) if valor not in (None, "") else None
    return int(m.group()) if m else None


def enriquecer_jugadores(ruta_excel: Path = RUTA_JUGADORES,
                         max_llamadas: int = MAX_LLAMADAS_DIA,
                         ruta_salida: Path = RUTA_JUGADORES_API) -> pd.DataFrame:
    """
    Ejercicio 3. Lee el Excel de jugadores, consulta api-football y añade
    fecha_nacimiento, altura_jugador (cm) y peso_jugador (kg).
    """
    jugadores = pd.read_excel(ruta_excel)
    if "nombre_jugador" in jugadores.columns:
        jugadores = jugadores.set_index("nombre_jugador")
    else:  # Excel exportado con el índice como primera columna
        jugadores = jugadores.set_index(jugadores.columns[0])
        jugadores.index.name = "nombre_jugador"
    if "seleccion_nacional" not in jugadores.columns:
        jugadores["seleccion_nacional"] = None

    cliente = ClienteApiFootball(leer_clave(), max_llamadas)
    nombres = [str(n) for n in jugadores.index]
    selecciones = jugadores["seleccion_nacional"].tolist()

    # a) + b) descarga masiva y emparejamiento local
    fichas = descargar_plantillas_mundial(cliente)
    emparejados, mapa_equipos = emparejar(nombres, selecciones, fichas)
    print(f"Emparejados con la descarga masiva: {len(emparejados)}/{len(nombres)}")

    # c) búsqueda individual de los que faltan (primero los de más minutos)
    pendientes = [i for i in range(len(nombres)) if i not in emparejados]
    if "minutos_jugados" in jugadores.columns:
        minutos = pd.to_numeric(jugadores["minutos_jugados"], errors="coerce").fillna(0).tolist()
        pendientes.sort(key=lambda i: -minutos[i])
    for k, i in enumerate(pendientes):
        try:
            ficha, punt = buscar_perfil(cliente, nombres[i], mapa_equipos.get(selecciones[i]))
        except CupoAgotado as e:
            print(f"Búsqueda individual detenida ({k}/{len(pendientes)} pendientes revisados): {e}")
            break
        except (ValueError, requests.RequestException) as e:
            print(f"Error buscando a {nombres[i]}: {e}")
            continue
        if ficha:
            emparejados[i] = (ficha, "perfil", round(punt, 3))

    # Volcado al DataFrame original
    fechas, alturas, pesos, log = [], [], [], []
    for i, nombre in enumerate(nombres):
        ficha, metodo, punt = emparejados.get(i, (None, "no encontrado", 0.0))
        fecha = pd.to_datetime(ficha["fecha"], errors="coerce") if ficha else pd.NaT
        altura = a_entero(ficha["altura"]) if ficha else None
        peso = a_entero(ficha["peso"]) if ficha else None
        fechas.append(fecha.date() if pd.notna(fecha) else NO_DISPONIBLE)
        alturas.append(altura if altura else NO_DISPONIBLE)
        pesos.append(peso if peso else NO_DISPONIBLE)
        log.append({"nombre_jugador": nombre, "metodo": metodo, "puntuacion": punt,
                    "id_api": ficha["id"] if ficha else None,
                    "nombre_api": ficha["nombre_api"] if ficha else None})

    jugadores["fecha_nacimiento"] = fechas
    jugadores["altura_jugador"] = alturas
    jugadores["peso_jugador"] = pesos

    ruta_salida.parent.mkdir(parents=True, exist_ok=True)
    jugadores.to_excel(ruta_salida)
    pd.DataFrame(log).to_csv(RUTA_LOG_EMPAREJAMIENTO, index=False)

    for col in ("fecha_nacimiento", "altura_jugador", "peso_jugador"):
        faltan = (jugadores[col].astype(str) == NO_DISPONIBLE).sum()
        print(f"  {col}: {len(jugadores) - faltan} con dato, {faltan} '{NO_DISPONIBLE}'")
    print(f"Llamadas reales a la API en esta ejecución: {cliente.llamadas}. "
          f"Guardado en {ruta_salida}")
    return jugadores


# ---------------------------------------------------------------------------
# Ejercicio 4: análisis de la fecha de nacimiento
# ---------------------------------------------------------------------------
def distribucion_nacimientos(fechas: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """
    Cuenta nacimientos por mes y por trimestre y los compara con lo esperado si
    los nacimientos fueran uniformes a lo largo del año (proporcional a los días
    de cada mes). Devuelve (tabla_meses, tabla_trimestres, resumen).
    """
    fechas = pd.to_datetime(fechas, errors="coerce").dropna()
    n = len(fechas)
    dias = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

    meses = pd.DataFrame({
        "mes": MESES,
        "jugadores": fechas.dt.month.value_counts().reindex(range(1, 13), fill_value=0).values,
    })
    meses["esperado"] = [n * d / 365.25 for d in dias]
    meses["pct"] = (meses["jugadores"] / n * 100).round(1) if n else 0

    trimestres = pd.DataFrame({
        "trimestre": ["T1 (Ene-Mar)", "T2 (Abr-Jun)", "T3 (Jul-Sep)", "T4 (Oct-Dic)"],
        "jugadores": [meses["jugadores"][i:i + 3].sum() for i in (0, 3, 6, 9)],
        "esperado": [meses["esperado"][i:i + 3].sum() for i in (0, 3, 6, 9)],
    })
    trimestres["pct"] = (trimestres["jugadores"] / n * 100).round(1) if n else 0
    trimestres["pct_esperado"] = (trimestres["esperado"] / n * 100).round(1) if n else 0

    resumen = {"n": n}
    if n:
        chi2 = float(((meses["jugadores"] - meses["esperado"]) ** 2 / meses["esperado"]).sum())
        resumen["chi2"] = chi2
        try:
            from scipy.stats import chi2 as dist_chi2
            resumen["p_valor"] = float(dist_chi2.sf(chi2, df=11))
        except ImportError:
            resumen["p_valor"] = None
        t4 = trimestres["jugadores"].iloc[3]
        resumen["ratio_t1_t4"] = trimestres["jugadores"].iloc[0] / t4 if t4 else None
    return meses, trimestres, resumen


def figura_meses(meses: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=meses["mes"], y=meses["jugadores"], name="Jugadores",
                marker_color="#1f5fa8", customdata=meses["pct"],
                hovertemplate="%{x}: %{y} jugadores (%{customdata}%)<extra></extra>")
    fig.add_scatter(x=meses["mes"], y=meses["esperado"], name="Esperado (reparto uniforme)",
                    mode="lines+markers", line=dict(color="#d62728", dash="dash"),
                    hovertemplate="%{x}: %{y:.1f} esperados<extra></extra>")
    fig.update_layout(title="Jugadores del Mundial 2026 por mes de nacimiento",
                      xaxis_title="Mes de nacimiento", yaxis_title="Nº de jugadores",
                      legend=dict(orientation="h", y=1.08, x=0), height=450)
    return fig


def figura_trimestres(trimestres: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=trimestres["trimestre"], y=trimestres["pct"], name="Observado",
                marker_color="#1f5fa8", text=trimestres["pct"].astype(str) + "%",
                textposition="outside")
    fig.add_bar(x=trimestres["trimestre"], y=trimestres["pct_esperado"], name="Esperado",
                marker_color="#bbbbbb")
    fig.update_layout(title="Porcentaje por trimestre de nacimiento", barmode="group",
                      yaxis_title="% de jugadores", height=450,
                      legend=dict(orientation="h", y=1.08, x=0))
    return fig


def texto_conclusion(trimestres: pd.DataFrame, resumen: dict) -> str:
    """Conclusión calculada a partir de los datos (no fija)."""
    if not resumen.get("n"):
        return "No hay fechas de nacimiento disponibles para el filtro elegido."
    t1, t4 = trimestres["pct"].iloc[0], trimestres["pct"].iloc[3]
    e1, e4 = trimestres["pct_esperado"].iloc[0], trimestres["pct_esperado"].iloc[3]
    partes = [
        f"Con {resumen['n']} jugadores con fecha conocida, el primer trimestre reúne "
        f"el {t1}% de los nacimientos y el último el {t4}% (se esperaría {e1}% y {e4}% "
        f"si la fecha de nacimiento no influyera)."
    ]
    if resumen.get("ratio_t1_t4"):
        partes.append(f"Hay {resumen['ratio_t1_t4']:.2f} nacidos en T1 por cada nacido en T4.")
    p = resumen.get("p_valor")
    if p is not None:
        if p < 0.05:
            partes.append(f"La distribución mensual difiere de la uniforme de forma "
                          f"estadísticamente significativa (χ² = {resumen['chi2']:.1f}, p = {p:.3g}).")
        else:
            partes.append(f"La diferencia con un reparto uniforme no es estadísticamente "
                          f"significativa (χ² = {resumen['chi2']:.1f}, p = {p:.3g}).")
    if t1 > t4 and (p is None or p < 0.05):
        partes.append("Es coherente con el efecto de la edad relativa: en categorías "
                      "inferiores, agrupadas por año natural, los nacidos a principios de "
                      "año son más maduros físicamente y tienden a ser seleccionados más.")
    return " ".join(partes)


# ===========================================================================
# PARTE B · OpenStreetMap
# ===========================================================================
def limpiar_nombres(estadios: list[str]) -> dict[str, str]:
    """
    Recibe una lista con los nombres de los estadios y devuelve un diccionario
    {nombre_original: nombre_para_la_API}.

    Los nombres oficiales del Mundial tienen el formato
    "Ciudad Stadium (Nombre comercial)"; el nombre comercial entre paréntesis
    es el que reconoce OpenStreetMap. Si un nombre no sigue ese formato se usa
    tal cual en lugar de descartarlo.
    """
    pattern = re.compile(r"\(([^)]+)\)")
    estadios_limpio = {}

    for n in estadios:
        nombre = pattern.search(n)
        if nombre:
            estadios_limpio[n] = nombre.group(1).strip()
        else:
            print(f"{n} no sigue el formato esperado; se buscará con el nombre completo")
            estadios_limpio[n] = n

    return estadios_limpio


def buscar_coordenadas(estadios: dict[str, str]) -> pd.DataFrame:
    """
    Recibe un diccionario {nombre_original: nombre_limpio} y consulta Nominatim.
    Primero busca por el nombre limpio y, si no hay resultado, por el original.
    Devuelve un DataFrame con nombre, lat, lon y fecha de extracción.
    """
    coord_dict = {"nombre": [], "lat": [], "lon": [], "extraido_en": []}

    for entero, limpio in estadios.items():
        datos = []
        for consulta in (limpio, entero):
            params = {
                "q": consulta,
                "format": "json",
                "limit": 1,
                "countrycodes": "us,ca,mx",  # sedes del Mundial 2026
            }
            try:
                r = sesion.get(URL_MAPS, params=params, timeout=10)
                r.raise_for_status()
                datos = r.json()
            except requests.RequestException as e:
                print(f"Error consultando '{consulta}': {e}")
                datos = []
            finally:
                time.sleep(1)  # política de uso de Nominatim: 1 petición/segundo

            if datos:
                break
        else:
            print(f"{entero} no ha podido ser encontrado.")
            continue

        datos = datos[0]
        coord_dict["nombre"].append(entero)
        coord_dict["lat"].append(float(datos["lat"]))
        coord_dict["lon"].append(float(datos["lon"]))
        coord_dict["extraido_en"].append(datetime.now().isoformat(timespec="seconds"))

    return pd.DataFrame(coord_dict)


def obtener_coordenadas(estadios_completo: list[str]) -> pd.DataFrame:
    """
    Devuelve las coordenadas de todos los estadios. Reutiliza el CSV si existe
    y solo consulta la API para los estadios que falten en él.
    """
    if RUTA_CSV.is_file():
        coord_estadios = pd.read_csv(RUTA_CSV)
    else:
        coord_estadios = pd.DataFrame(columns=["nombre", "lat", "lon", "extraido_en"])

    faltan = [e for e in estadios_completo if e not in set(coord_estadios["nombre"])]
    if faltan:
        nuevos = buscar_coordenadas(limpiar_nombres(faltan))
        if not nuevos.empty:
            coord_estadios = pd.concat([coord_estadios, nuevos], ignore_index=True)
            RUTA_CSV.parent.mkdir(parents=True, exist_ok=True)
            coord_estadios.to_csv(RUTA_CSV, index=False)

    return coord_estadios


def orden_ronda(ronda: str) -> int:
    """Posición de una ronda en el torneo según PATRONES_RONDA (99 si no se reconoce)."""
    texto = str(ronda).lower()
    for patron, posicion in PATRONES_RONDA:
        if re.search(patron, texto):
            return posicion
    return 99


def datos_mapa(coords: pd.DataFrame, partidos: pd.DataFrame) -> pd.DataFrame:
    """
    Recibe los estadios con sus coordenadas y los partidos, y devuelve una fila
    por (estadio, ronda) con:
      - partidos: número de partidos jugados en el estadio en esa ronda
      - goles: goles marcados en juego (incluida la prórroga; las tandas de
        penaltis no cuentan como goles)
    junto con lat, lon, ciudad y país del estadio.
    """
    df = partidos.copy()
    for col in ("marcador_local", "marcador_visitante"):
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    df["goles"] = df["marcador_local"] + df["marcador_visitante"]

    agregado = (
        df.groupby(["estadio", "ronda"], as_index=False)
        .agg(
            partidos=("estadio", "size"),
            goles=("goles", "sum"),
            ciudad=("ciudad_partido", "first"),
            pais=("pais_partido", "first"),
        )
    )
    agregado["goles"] = agregado["goles"].astype(int)

    resultado = agregado.merge(
        coords[["nombre", "lat", "lon"]],
        left_on="estadio",
        right_on="nombre",
        how="left",
    ).drop(columns="nombre")

    sin_coord = resultado.loc[resultado["lat"].isna(), "estadio"].unique()
    if len(sin_coord):
        print("Estadios sin coordenadas (no se mostrarán):", ", ".join(sin_coord))

    return resultado.dropna(subset=["lat", "lon"])


def filtrar_ronda(df_mapa: pd.DataFrame, ronda: str) -> pd.DataFrame:
    """
    Agrega los datos por estadio para la ronda elegida (o para todo el torneo).
    Los estadios sin partidos en esa ronda se conservan con 0 partidos para
    poder mostrarlos en gris.
    """
    base = df_mapa if ronda == OPCION_TODAS else df_mapa[df_mapa["ronda"] == ronda]
    por_estadio = base.groupby("estadio", as_index=False).agg(
        partidos=("partidos", "sum"), goles=("goles", "sum")
    )

    estadios = df_mapa.drop_duplicates("estadio")[["estadio", "ciudad", "pais", "lat", "lon"]]
    res = estadios.merge(por_estadio, on="estadio", how="left")
    res[["partidos", "goles"]] = res[["partidos", "goles"]].fillna(0).astype(int)
    res["goles_por_partido"] = (res["goles"] / res["partidos"].where(res["partidos"] > 0)).round(2)
    return res.sort_values("partidos", ascending=False)


def figura_mapa(df: pd.DataFrame, ronda: str) -> go.Figure:
    """Mapa de Norteamérica: tamaño de burbuja = partidos, color = goles."""
    jugados = df[df["partidos"] > 0]
    vacios = df[df["partidos"] == 0]

    fig = px.scatter_geo(
        jugados,
        lat="lat",
        lon="lon",
        size="partidos",
        color="goles",
        color_continuous_scale="YlOrRd",
        size_max=40,
        hover_name="estadio",
        hover_data={
            "ciudad": True,
            "pais": True,
            "partidos": True,
            "goles": True,
            "goles_por_partido": True,
            "lat": False,
            "lon": False,
        },
        labels={
            "partidos": "Partidos",
            "goles": "Goles",
            "goles_por_partido": "Goles/partido",
            "ciudad": "Ciudad",
            "pais": "País",
        },
        scope="north america",
        title=f"Estadios del Mundial 2026 — {ronda}",
    )
    # Borde oscuro para que las burbujas claras se distingan del fondo
    fig.update_traces(marker=dict(line=dict(width=1, color="#333333"), opacity=0.85))

    if not vacios.empty:
        fig.add_trace(
            go.Scattergeo(
                lat=vacios["lat"],
                lon=vacios["lon"],
                mode="markers",
                marker=dict(size=7, color="lightgrey", line=dict(width=1, color="grey")),
                name="Sin partidos en esta ronda",
                text=vacios["estadio"],
                hovertemplate="%{text}<br>Sin partidos en esta ronda<extra></extra>",
            )
        )

    fig.update_geos(
        showcountries=True,
        countrycolor="#999999",
        showsubunits=True,
        subunitcolor="#dddddd",
        showland=True,
        landcolor="#f4f1ea",
        showlakes=True,
        lakecolor="#dbe9f6",
        lataxis_range=[12, 55],
        lonaxis_range=[-130, -60],
    )
    fig.update_layout(
        height=650,
        margin=dict(l=0, r=0, t=50, b=0),
        coloraxis_colorbar=dict(title="Goles"),
        legend=dict(orientation="h", yanchor="bottom", y=0, xanchor="left", x=0),
    )
    return fig


# ===========================================================================
# Dashboard (Streamlit)
# ===========================================================================
@st.cache_data(show_spinner="Cargando partidos y coordenadas de estadios...")
def cargar_datos() -> pd.DataFrame:
    """Lee el Excel de partidos, obtiene coordenadas y prepara la tabla del mapa."""
    partidos = pd.read_excel(RUTA_PARTIDOS)
    estadios_completo = list(partidos["estadio"].dropna().unique())
    coord_estadios = obtener_coordenadas(estadios_completo)
    return datos_mapa(coord_estadios, partidos)


@st.cache_data(show_spinner="Cargando jugadores con datos de la API...")
def cargar_jugadores_api() -> pd.DataFrame:
    df = pd.read_excel(RUTA_JUGADORES_API)
    fechas = df["fecha_nacimiento"].replace(NO_DISPONIBLE, pd.NaT)
    df["fecha_nacimiento"] = pd.to_datetime(fechas, errors="coerce")
    return df


def pestana_estadios():
    df_mapa = cargar_datos()
    rondas = sorted(df_mapa["ronda"].dropna().unique(), key=lambda r: (orden_ronda(r), str(r)))
    ronda = st.selectbox("Ronda", [OPCION_TODAS, *rondas])
    st.caption("Tamaño de la burbuja: partidos jugados. Color: goles marcados "
               "(sin contar tandas de penaltis).")

    df = filtrar_ronda(df_mapa, ronda)

    c1, c2, c3, c4 = st.columns(4)
    total_partidos = int(df["partidos"].sum())
    total_goles = int(df["goles"].sum())
    c1.metric("Estadios con partidos", int((df["partidos"] > 0).sum()))
    c2.metric("Partidos", total_partidos)
    c3.metric("Goles", total_goles)
    c4.metric("Goles por partido", f"{total_goles / total_partidos:.2f}" if total_partidos else "—")

    st.plotly_chart(figura_mapa(df, ronda), width="stretch")

    with st.expander("Datos por estadio"):
        st.dataframe(
            df[["estadio", "ciudad", "pais", "partidos", "goles", "goles_por_partido", "lat", "lon"]],
            hide_index=True,
            width="stretch",
        )


def pestana_nacimientos():
    if not RUTA_JUGADORES_API.is_file():
        st.warning(
            f"Aún no existe {RUTA_JUGADORES_API.name}. Ejecute primero la extracción: "
            "`python section_4/bloque4.py` con la variable de entorno API_FOOTBALL_KEY."
        )
        if leer_clave() and st.button("Extraer ahora desde la API (puede tardar varios minutos)"):
            with st.spinner("Consultando api-football..."):
                enriquecer_jugadores()
            st.cache_data.clear()
            st.rerun()
        return

    df = cargar_jugadores_api()
    c1, c2 = st.columns(2)
    posiciones = sorted(df["posicion"].dropna().unique()) if "posicion" in df else []
    selecciones = sorted(df["seleccion_nacional"].dropna().unique()) if "seleccion_nacional" in df else []
    pos = c1.selectbox("Posición", [OPCION_TODOS, *posiciones])
    sel = c2.selectbox("Selección", [OPCION_TODOS, *selecciones])
    if pos != OPCION_TODOS:
        df = df[df["posicion"] == pos]
    if sel != OPCION_TODOS:
        df = df[df["seleccion_nacional"] == sel]

    meses, trimestres, resumen = distribucion_nacimientos(df["fecha_nacimiento"])
    sin_fecha = int(df["fecha_nacimiento"].isna().sum())

    m1, m2, m3 = st.columns(3)
    m1.metric("Jugadores con fecha", resumen["n"])
    m2.metric("Sin fecha disponible", sin_fecha)
    m3.metric("Ratio nacidos T1 / T4",
              f"{resumen['ratio_t1_t4']:.2f}" if resumen.get("ratio_t1_t4") else "—")

    g1, g2 = st.columns([3, 2])
    g1.plotly_chart(figura_meses(meses), width="stretch")
    g2.plotly_chart(figura_trimestres(trimestres), width="stretch")
    st.info(texto_conclusion(trimestres, resumen))
    if sel != OPCION_TODOS:
        st.caption("Con una sola selección (≈26 jugadores) la muestra es demasiado "
                   "pequeña para sacar conclusiones estadísticas.")


def dashboard():
    st.set_page_config(page_title="Mundial 2026 — Bloque 4", layout="wide")
    st.title("Mundial 2026 — Datos enriquecidos vía API")
    tab_est, tab_nac = st.tabs(["Estadios (OpenStreetMap)", "Fecha de nacimiento (api-football)"])
    with tab_est:
        pestana_estadios()
    with tab_nac:
        pestana_nacimientos()


# ===========================================================================
# Ejecución por línea de comandos
# ===========================================================================
def main_cli():
    parser = argparse.ArgumentParser(description="Bloque 4: extracción vía API")
    parser.add_argument("--jugadores", type=Path, default=RUTA_JUGADORES,
                        help="Excel con nombres de jugadores")
    parser.add_argument("--estadios", type=Path, default=RUTA_PARTIDOS,
                        help="Excel con una columna 'estadio'")
    parser.add_argument("--max-llamadas", type=int, default=MAX_LLAMADAS_DIA,
                        help="Tope de llamadas reales a api-football en esta ejecución")
    parser.add_argument("--solo", choices=["jugadores", "estadios"],
                        help="Ejecutar solo una de las dos extracciones")
    args = parser.parse_args()

    if args.solo != "jugadores":
        estadios = list(pd.read_excel(args.estadios)["estadio"].dropna().unique())
        coords = obtener_coordenadas(estadios)
        print(f"Coordenadas disponibles: {len(coords)} estadios -> {RUTA_CSV}")

    if args.solo != "estadios":
        if not leer_clave():
            print("Falta la clave de api-football: defina API_FOOTBALL_KEY o cree "
                  f"{RUTA_CLAVE}. Se usará solo lo que haya en caché.")
        enriquecer_jugadores(args.jugadores, args.max_llamadas)

    print("\nPara ver el dashboard: streamlit run section_4/bloque4.py")


if __name__ == "__main__":
    if st.runtime.exists():  # lanzado con `streamlit run`
        dashboard()
    else:                    # lanzado con `python bloque4.py`
        main_cli()
