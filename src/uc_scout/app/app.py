"""Dashboard UC Scout (§5.13). Streamlit, local.

Lee data/processed/ (pipeline o demo) y no recalcula nada. Proveedor, perfil y
cobertura son parte de la vista, no opciones escondidas (§5.13, §5.18, §5.19).

Uso:  uv run streamlit run src/uc_scout/app/app.py                         (solo ranking)
      UC_SCOUT_PESTANAS=todas uv run streamlit run src/uc_scout/app/app.py  (todas las pestañas)
"""
import os

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from uc_scout.app import datos as D
from uc_scout.ml import arquetipos as ARQ
from uc_scout.ml import indicadores as MIND
from uc_scout.ml import matriz as MAT
from uc_scout.ml import similaridad as SIM
from uc_scout.scoring import contexto as CTX

# Valor de mercado y contrato: visibles y filtrables desde el 2026-12-05 (antes ocultos
# tras UC_SCOUT_MERCADO para la demo a gerencia). Salen del export de liga de Wyscout.

def euros(v: float) -> str:
    """300000 → '300K', 2000000 → '2M', 1500000 → '1.5M'."""
    if v >= 1_000_000:
        return f'{v / 1e6:.2f}'.rstrip('0').rstrip('.') + 'M'
    return f'{v / 1e3:.0f}K'


AZUL = '#2a78d6'          # serie única (dataviz, palette.md slot 1)

st.set_page_config(page_title='UC Scout', page_icon='⚽', layout='wide')
# Barra lateral compacta: que todos los controles quepan sin hacer scroll (2026-12-05).
st.markdown('''<style>
[data-testid="stSidebarHeader"] {height: 1.5rem; padding: 0.25rem 1rem 0 1rem;}
[data-testid="stSidebarUserContent"] {padding-top: 0.5rem; padding-bottom: 0.5rem;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap: 0.7rem;}
[data-testid="stSidebar"] h1 {font-size: 1.35rem; padding: 0; margin: 0 0 0.35rem 0; line-height: 1.6;}
[data-testid="stSidebar"] h3 {font-size: 1rem; padding: 0; margin: 0 0 0.35rem 0; line-height: 1.6;}
[data-testid="stSidebar"] hr {margin: 0.5rem 0;}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] {min-height: 1rem; margin-bottom: -0.1rem;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {margin-top: -0.3rem;}
[data-testid="stSidebar"] [data-testid="stSlider"] {padding-bottom: 0.1rem;}
[data-testid="stSidebar"] [data-baseweb="select"] > div {min-height: 2.1rem;}
</style>''', unsafe_allow_html=True)


@st.cache_data
def _cargar(proveedor: str, version: str) -> D.Datos:
    return D.cargar(proveedor)


@st.cache_data
def _arquetipos(proveedor: str, puesto: str, version: str):
    m = MAT.construir(_cargar(proveedor, version).criterios, puesto)
    try:
        a = ARQ.ajustar(m)
    except ValueError:                 # muy pocos jugadores para agrupar
        return m, None, None
    return m, a, ARQ.validar(m, a)


@st.cache_data
def _indicadores_ml(proveedor: str, puesto: str, version: str, perfil: str):
    """Matriz jugador × indicador del puesto, los pesos del perfil del club por
    indicador, su métrica aprendida (None si no mejora) y la validación que la decidió."""
    ind = _cargar(proveedor, version).indicadores
    m = MIND.construir(ind, puesto)
    w_crit, _ = D.vector(proveedor, puesto, perfil)
    pesos = SIM.pesos_indicadores(ind, puesto, w_crit, m.X.columns)
    # SICS con los torneos juntados en un año (config/temporada_sics.yaml): los pares
    # "mismo jugador, otro torneo" salen de los indicadores por torneo que guarda el
    # pipeline, y la métrica aprendida ahí se aplica a la matriz anual.
    torneos = D.CARPETA / f'{proveedor}_indicadores_torneos.parquet'
    if not torneos.exists():
        W, info = SIM.metrica_para(m, pesos=pesos)
        return m, pesos, W, info
    mt = MIND.construir(pd.read_parquet(torneos), puesto)
    W, info = SIM.metrica_para(mt, pesos=pesos.reindex(mt.X.columns).fillna(0.0))
    if W is not None:
        m = MIND.MatrizIndicadores(m.proveedor, m.puesto, m.X.reindex(columns=mt.X.columns), m.descartados)
        pesos = pesos.reindex(mt.X.columns).fillna(0.0)
    return m, pesos, W, info


def etiqueta(fila) -> str:
    """Nombre del jugador; con la liga si el ranking junta varias."""
    return f"{fila.nombre} · {fila.liga}" if entre_ligas else str(fila.nombre)


def _minuscula(frase: str) -> str:
    """Primera letra en minúscula, para insertar la frase a media oración."""
    return frase[:1].lower() + frase[1:]


def pct(x: float) -> str:
    return f'{x:.0%}'


man = D.manifiesto()
provs = D.disponibles()
if not provs:
    st.title('UC Scout')
    st.warning('No hay scores calculados en `data/processed/`.\n\n'
               '- Datos reales: `uv run python -m uc_scout.pipeline`\n'
               '- Liga de demostración: `uv run python -m uc_scout.demo`')
    st.stop()

# ---------------------------------------------------------------- barra lateral
with st.sidebar:
    st.title('UC Scout')
    prov = st.radio('Proveedor', provs, format_func=D.PROVEEDORES.get, horizontal=True,
                    help='Cada proveedor es un modelo completo y aparte. Nunca se mezclan (§5.2).')
    d = _cargar(prov, man.get('version_config', ''))
    ligas = sorted(d.perfiles.liga.unique())
    entre_ligas = st.toggle('Comparar entre ligas', value=False,
                            help=f'Junta en una sola lista las ligas que tienen peso y ordena por el score '
                                 f'ajustado: {_minuscula(CTX.lectura_ajustado())} (§5.4).')
    # Abre en la liga de referencia del club (Ecuador Serie A), no en la primera por orden alfabético.
    ref = CTX._indice(CTX.config()['ligas'], prov)
    ini = next((i for i, l in enumerate(ligas)
                if ref.get(CTX.plegar(l), (None,))[0] == CTX.config().get('referencia')), 0)
    liga = st.selectbox('Liga', ligas, index=ini, disabled=entre_ligas)
    # Sin selector de temporada (decisión del autor, 2026-11-28): un solo grupo por
    # liga, el año más reciente. En SICS los torneos ya vienen juntados en el año
    # (config/temporada_sics.yaml); en Wyscout, los años anteriores que aparecen
    # por la carrera de algún jugador no se ofrecen.
    temps = sorted(d.perfiles[d.perfiles.liga == liga].temporada.unique(), reverse=True)
    temp = temps[0]
    st.caption(f'Temporada {temp}')
    puestos = [p for p in D.catalogo()['orden'] if p in set(d.perfiles.puesto)]
    puesto = st.selectbox('Puesto', puestos)
    perfiles = D.perfiles_de(puesto)
    perfil = st.selectbox('Ordenar por perfil', list(perfiles), format_func=perfiles.get)

    st.divider()
    st.subheader('Filtros')
    mer = D.mercado()
    fuera_de_la_comparacion = []
    if entre_ligas:
        base, fuera_de_la_comparacion = D.ranking_entre_ligas(d, temp, puesto, perfil, mer)
    else:
        base = D.ranking(d, liga, temp, puesto, perfil, mer)
    min_min = int(base.minutos.min()) if len(base) and base.minutos.notna().any() else 0
    max_min = int(base.minutos.max()) if len(base) and base.minutos.notna().any() else 0
    minutos = st.slider('Minutos mínimos', min_min, max(max_min, min_min + 1), min_min, step=90)
    edad = None
    if 'edad' in base and base.edad.notna().any():
        lo, hi = int(base.edad.min()), int(base.edad.max())
        edad = st.slider('Edad', lo, max(hi, lo + 1), (lo, max(hi, lo + 1)))
    # Sin filtro de pie dominante (decisión del autor, 2026-12-05).
    # Valor de mercado y fin de contrato (§5.9): los trae el export de liga de Wyscout
    # (en SICS, del mismo jugador por la tabla maestra). Transfermarkt, si se corre, manda.
    costo, sin_valor = None, True
    if 'valor_eur' in base and base.valor_eur.notna().any():
        # Escalones legibles: de 25k en 25k hasta 1M, de 250k en 250k después.
        tope = float(base.valor_eur.max())
        pasos = [v for v in range(0, 1_000_000, 25_000)] + [v for v in range(1_000_000, 50_000_001, 250_000)]
        pasos = [v for v in pasos if v < tope] + [next(v for v in pasos if v >= tope)]
        costo = st.select_slider('Valor de mercado máximo (€)', pasos, value=pasos[-1], format_func=euros,
                          help='Valor de mercado de Wyscout. Es una referencia, no el costo real de un traspaso.')
        sin_valor = st.checkbox('Incluir jugadores sin valor', value=True,
                                help=f'{base.valor_eur.isna().mean():.0%} de este grupo no tiene valor en Wyscout.')
    vence, sin_contrato = None, True
    if 'contrato_hasta' in base and base.contrato_hasta.notna().any():
        opciones = {'Cualquier fecha': None, 'En 6 meses o menos': 6, 'En 12 meses o menos': 12,
                    'En 18 meses o menos': 18, 'En 24 meses o menos': 24}
        elegido = st.selectbox('Contrato vence', list(opciones),
                               help='Fecha de fin de contrato que trae Wyscout, contada desde hoy.')
        if opciones[elegido]:
            vence = pd.Timestamp.today().normalize() + pd.DateOffset(months=opciones[elegido])
            sin_contrato = st.checkbox('Incluir jugadores sin fecha de contrato', value=False)

    # Sin pie de versión de config en el menú (decisión del autor, 2026-12-05); sigue en
    # data/processed/manifiesto.json.

if man.get('sintetico'):
    st.error('**Liga sintética de demostración.** Ningún número describe a un jugador real: '
             'sirve para ver el dashboard mientras no hay partidos (`uc_scout.demo`).', icon='🧪')

w, medible = D.vector(prov, puesto, perfil)
cat = D.catalogo()['criterios']
nombre_perfil = perfiles[perfil]

# Pestañas visibles. Por defecto solo el ranking (demo a gerencia deportiva,
# 2026-10-08); las demás siguen aquí y se activan sin tocar código:
#   UC_SCOUT_PESTANAS=todas   o una lista, p. ej.  UC_SCOUT_PESTANAS=ranking,ficha
PESTANAS = {'ranking': 'Ranking', 'ficha': 'Ficha del jugador',
            'parecidos': 'Parecidos', 'cobertura': 'Cobertura'}
_pedidas = os.environ.get('UC_SCOUT_PESTANAS', 'ranking').replace(' ', '')
visibles = list(PESTANAS) if _pedidas == 'todas' else \
    ['ranking'] + [k for k in PESTANAS if k != 'ranking' and k in _pedidas.split(',')]   # el ranking siempre: las demás usan su lista
tabs = ({visibles[0]: st.container()} if len(visibles) == 1
        else dict(zip(visibles, st.tabs([PESTANAS[k] for k in visibles]))))

# ---------------------------------------------------------------- ranking
with tabs['ranking']:
    st.header(f'{puesto} · {nombre_perfil}')
    if entre_ligas:
        ref = CTX.config()['referencia']
        st.caption(f"{D.PROVEEDORES[prov]} · **varias ligas** · {temp} · escala de **{ref}**")
        st.info(f'**Score ajustado: {_minuscula(CTX.lectura_ajustado())}.**\n\n'
                f'Cada jugador se mide primero contra los de su puesto en **su propia liga** (score en su '
                f'liga, 0-100). Después se lleva a la escala de {ref}: '
                f'**score ajustado = score en su liga × peso de su liga × peso de su equipo**. '
                f'Se muestran los tres números: el ajustado nunca va solo, y puede pasar de 100.')
        if fuera_de_la_comparacion:
            st.warning('Fuera de la comparación, sin peso de liga: ' + '; '.join(fuera_de_la_comparacion))
    else:
        st.caption(f'{D.PROVEEDORES[prov]} · {liga} · {temp} · score 0-100 frente a los jugadores '
                   f'del mismo puesto en esta liga')

    no_med = [c for c in D.catalogo()['orden'][puesto] if c not in w.index or w[c] == 0]
    orig = D.pesos_originales(puesto, perfil)
    c1, c2, c3 = st.columns(3)
    c1.metric('Parte del perfil que mide este proveedor', pct(medible),
              help='Peso del vector del club en criterios que este proveedor puede medir. '
                   'El resto se reparte en proporción entre los medibles (§5.18).')
    c2.metric('Criterios medibles', f'{len(w[w > 0])} de {len(orig)}')
    r = base[base.minutos >= minutos]
    if edad:
        r = r[r.edad.between(*edad) | r.edad.isna()]
    if costo is not None:
        r = r[(r.valor_eur <= costo) | (r.valor_eur.isna() & sin_valor)]
    if vence is not None:
        r = r[(r.contrato_hasta <= vence) | (r.contrato_hasta.isna() & sin_contrato)]
    c3.metric('Jugadores en el ranking', len(r))
    if not entre_ligas:
        hueco = D.sin_dato_grupo(d, liga, temp, puesto)
        if hueco:
            st.info(f'{len(hueco)} criterios sin dato para **todos** los jugadores de esta liga '
                    f'(p. ej., faltan los JSON de SICS): su peso se reparte entre los demás, '
                    f'como lo que el proveedor no mide. ' + ', '.join(f'`{c}`' for c in hueco), icon='ℹ️')

    if no_med:
        with st.expander(f'{len(no_med)} criterios sin dato en {D.PROVEEDORES[prov]}: los resuelve el ojeador'):
            st.dataframe(pd.DataFrame({'Criterio': [cat[c]['nombre'] for c in no_med],
                                       'Peso que puso el club': [orig.get(c, 0) for c in no_med]}),
                         hide_index=True, column_config={
                             'Peso que puso el club': st.column_config.NumberColumn(format='percent')})

    cols = (['posicion', 'nombre', 'equipo', 'liga', 'edad', 'minutos', 'score', 'puntos', 'factor_liga',
             'factor_equipo', 'puntos_ajustados', 'valor_eur', 'contrato_hasta']
            if entre_ligas else
            ['posicion', 'nombre', 'equipo', 'edad', 'minutos', 'partidos', 'score', 'puntos',
             'valor_eur', 'contrato_hasta'])
    # Sin columna de cobertura (decisión del autor, 2026-12-05): casi todas las filas
    # daban 100 %. Sigue en la ficha del jugador y en la pestaña Cobertura.
    # Valor y contrato se muestran si el grupo trae alguno (Wyscout, o Transfermarkt).
    cols = [c for c in cols if c not in ('valor_eur', 'contrato_hasta', 'partidos') or (c in r and r[c].notna().any())]
    st.caption('Haz clic en la casilla de la izquierda de una fila para elegir a ese jugador en '
               '«Ficha del jugador» y «Parecidos».')
    evento = st.dataframe(   # 'score' es el número y 'puntos' la barra: el mismo valor, dos lecturas
        r.assign(score=r.puntos)[[c for c in cols if c in r or c == 'score']], hide_index=True, width='stretch',
        on_select='rerun', selection_mode='single-row', key='tabla_ranking',
        column_config={
            'posicion': st.column_config.NumberColumn('#', width='small'),
            'nombre': 'Jugador', 'equipo': 'Equipo', 'edad': st.column_config.NumberColumn('Edad'),
            'minutos': st.column_config.NumberColumn('Minutos', format='%d'),
            'partidos': st.column_config.NumberColumn('PJ'),
            'score': st.column_config.NumberColumn('Score', format='%.0f',
                                                   help='Mismo valor que la barra, en número.'),
            'puntos': st.column_config.ProgressColumn('Score 0-100', min_value=0, max_value=100, format='%.0f',
                                                      help='Percentil ponderado por el perfil, dentro de puesto, liga y temporada (§5.4).'),
            'cobertura': st.column_config.NumberColumn('Cobertura', format='percent',
                                                       help='Parte de lo medible con dato en este jugador.'),
            'valor_eur': st.column_config.NumberColumn('Valor (€)', format='compact',
                                                       help='Valor de mercado (Wyscout; Transfermarkt si se corrió).'),
            'contrato_hasta': st.column_config.DateColumn('Contrato hasta', format='YYYY-MM-DD'), 'liga': 'Liga',
            'factor_liga': st.column_config.NumberColumn('Peso liga', format='%.2f',
                                                         help='Multiplicador de la liga; la de referencia vale 1.'),
            'factor_equipo': st.column_config.NumberColumn('Peso equipo', format='%.2f',
                                                           help='Vacío = sin ajuste por equipo (1).'),
            'puntos_ajustados': st.column_config.NumberColumn(
                'Score ajustado', format='%.0f',
                help=f'{CTX.lectura_ajustado()}. Score en su liga × peso de liga × peso de equipo. '
                     'Puede pasar de 100.'),
        })
    # Clic en una fila → ese jugador queda elegido en la ficha y en parecidos. Solo
    # cuando cambia la fila elegida: si no, pisaría lo que se elija a mano allí.
    filas = evento.selection.rows if evento is not None else []
    elegido = r.index[filas[0]] if filas and filas[0] < len(r) else None
    if elegido is not None and st.session_state.get('_ultimo_clic') != elegido:
        st.session_state['_ultimo_clic'] = elegido
        st.session_state['ficha'] = elegido
        st.session_state['ref'] = elegido
        st.toast(f'{etiqueta(r.loc[elegido])}: elegido en «Ficha del jugador» y «Parecidos».')

# ---------------------------------------------------------------- ficha
if 'ficha' in tabs:
    with tabs['ficha']:
        if r.empty:
            st.info('No hay jugadores con estos filtros.')
        else:
            if st.session_state.get('ficha') not in r.index:     # cambió la lista (liga, puesto, filtros)
                st.session_state.pop('ficha', None)
            sel = st.selectbox('Jugador', r.index, format_func=lambda i: etiqueta(r.loc[i]), key='ficha')
            fila = r.loc[sel]
            jug, liga_j = fila.jugador, fila.get('liga', liga)
            st.header(fila.nombre)
            st.caption(f"{fila.get('equipo', '')} · {puesto} · {D.PROVEEDORES[prov]} · {liga_j} {temp}")
            k1, k2, k3, k4 = st.columns(4)
            k1.metric(f'Score · {nombre_perfil}', f'{fila.puntos:.0f}')
            k2.metric('Posición', f'{int(fila.posicion)} de {len(base)}')
            if entre_ligas:
                k1.caption(f"Ajustado: **{fila.puntos_ajustados:.0f}** (× {fila.factor_liga:.2f} peso de liga). "
                           f"{CTX.lectura_ajustado()}.")
            k3.metric('Minutos', f'{fila.minutos:.0f}')
            k4.metric('Cobertura', pct(fila.cobertura))
            if pd.notna(fila.get('tm_metodo')):
                if pd.notna(fila.get('tm_tm_id')):
                    partes = [f"Valor {euros(fila.valor_eur)} €" if pd.notna(fila.valor_eur) else None,
                              f"contrato hasta {fila.contrato_hasta}" if pd.notna(fila.contrato_hasta) else None,
                              f"cedido por {fila.cedido_por}" if pd.notna(fila.cedido_por) else None,
                              f"agente {fila.tm_agente}" if pd.notna(fila.get('tm_agente')) else None,
                              f"club en Transfermarkt: {fila.tm_club}" if pd.notna(fila.get('tm_club')) else None]
                    st.caption('**Transfermarkt** · ' + ' · '.join(p for p in partes if p)
                               + f" · enlace `{fila.tm_metodo}`")
                else:
                    st.caption(f"**Transfermarkt**: sin enlace (`{fila.tm_metodo}`).")

            fc = D.ficha_criterios(d, jug, liga_j, temp, perfil)
            med = fc[fc.estado == 'medido']
            st.subheader('Criterios')
            st.caption('Barra = score del criterio (percentil 0-100 en su grupo). Ordenados por el peso '
                       'que el perfil le da a cada uno; el peso aplicado ya incluye el reparto de lo no medible '
                       'y de lo que falta en toda la liga.')
            graf = med.assign(peso=med.peso_aplicado).sort_values('peso', ascending=False)
            ch = (alt.Chart(graf).mark_bar(color=AZUL, cornerRadiusEnd=4, height=14)
                  .encode(x=alt.X('score:Q', scale=alt.Scale(domain=[0, 100]), title='Score del criterio'),
                          y=alt.Y('criterio:N', sort=list(graf.criterio), title=None, axis=alt.Axis(labelLimit=380)),
                          tooltip=[alt.Tooltip('criterio:N', title='Criterio'),
                                   alt.Tooltip('score:Q', title='Score', format='.0f'),
                                   alt.Tooltip('peso_club:Q', title='Peso del club', format='.0%'),
                                   alt.Tooltip('peso_aplicado:Q', title='Peso aplicado', format='.0%'),
                                   alt.Tooltip('fidelidad:N', title='Fidelidad')]))
            regla = alt.Chart(pd.DataFrame({'x': [50]})).mark_rule(strokeDash=[4, 4], opacity=0.5).encode(x='x:Q')
            st.altair_chart((ch + regla).properties(height=max(120, 26 * len(graf))), width='stretch')

            st.dataframe(
                fc[['criterio_id', 'criterio', 'peso_club', 'peso_aplicado', 'score', 'fidelidad', 'estado_txt']],
                hide_index=True, width='stretch',
                column_config={'criterio_id': 'ID', 'criterio': 'Criterio',
                               'peso_club': st.column_config.NumberColumn('Peso del club', format='percent'),
                               'peso_aplicado': st.column_config.NumberColumn('Peso aplicado', format='percent'),
                               'score': st.column_config.NumberColumn('Score', format='%.0f'),
                               'fidelidad': 'Fidelidad', 'estado_txt': 'Estado'})

            st.subheader('Indicadores de un criterio')
            cid = st.selectbox('Criterio', med.criterio_id, format_func=lambda c: f'{c} · {cat[c]["nombre"]}')
            fi = D.ficha_indicadores(d, jug, liga_j, temp, cid)
            st.dataframe(
                fi[['indicador', 'valor', 'valor_encogido', 'percentil', 'sentido', 'tamano_grupo']],
                hide_index=True, width='stretch',
                column_config={'indicador': 'Indicador',
                               'valor': st.column_config.NumberColumn('Valor', format='%.2f'),
                               'valor_encogido': st.column_config.NumberColumn(
                                   'Valor ajustado', format='%.2f',
                                   help='Con pocos minutos o intentos se acerca a la media del grupo (§5.21).'),
                               'percentil': st.column_config.NumberColumn('Percentil', format='%.0f'),
                               'sentido': 'Sentido', 'tamano_grupo': 'Tamaño del grupo'})
            st.caption('`sin_definir` = rasgo de estilo: se muestra pero no puntúa hasta que el club lo defina.')
            with st.expander('De qué partidos sale este criterio'):
                tz = D.traza(d, jug, liga_j, temp, cid)
                if tz.empty:
                    st.caption('Sin tabla por partido en estos datos.')
                else:
                    st.caption('Columnas crudas que usan los indicadores, partido a partido; la temporada es la '
                               'suma, y un nulo en un partido anula esa columna en la temporada (§5.15, §5.21).')
                    st.dataframe(tz, hide_index=True, width='stretch')

            st.subheader('El mismo jugador en el otro proveedor')
            otro = next((x for x in provs if x != prov), None)
            cands = D.en_los_otros(prov, jug, D.maestra()) if otro else []
            if otro is None:
                st.caption('Solo hay datos de un proveedor.')
            elif not cands:
                st.caption(f'No está enlazado con {D.PROVEEDORES[otro]} en la tabla maestra (§4.6).')
            else:
                do = _cargar(otro, man.get('version_config', ''))
                lado = pd.DataFrame()
                for jo in cands:          # el primer enlace con datos en esta temporada
                    lado = D.lado_a_lado(d, jug, do, jo, temp)
                    if not lado.empty:
                        break
                if lado.empty:
                    st.caption(f'{D.PROVEEDORES[otro]} no tiene a este jugador en {temp}.')
                else:
                    st.caption('Dos lecturas independientes: cada score es relativo a su propio grupo y a su '
                               'propio dato, y **no se promedian** (§5.2). Si discrepan, la diferencia es '
                               'información, no un error a corregir.')
                    st.caption(' · '.join(f'**{k}**: {v}' for k, v in lado.attrs['contexto'].items()))
                    st.dataframe(lado, hide_index=True, width='stretch',
                                 column_config={c: st.column_config.NumberColumn(c, format='%.0f')
                                                for c in D.PROVEEDORES.values() if c in lado})

# ---------------------------------------------------------------- parecidos
if 'parecidos' in tabs:
    with tabs['parecidos']:
        st.header('Jugadores parecidos')
        st.caption(f'Parecidos en lo que el club premia para **{nombre_perfil}**: cada estadística pesa lo que '
                   f'pesa su criterio en ese perfil (cámbialo en «Ordenar por perfil»). Mismo proveedor '
                   f'({D.PROVEEDORES[prov]}) y mismo puesto. Se parecen si destacan y flaquean en lo mismo, no '
                   f'por tener el mismo nivel: para el nivel está el ranking. Componente de ML del TFM (§5.20).')
        if r.empty:
            st.info('No hay jugadores con estos filtros.')
        else:
            m, a, val = _arquetipos(prov, puesto, man.get('version_config', ''))
            mi, pw, W, info = _indicadores_ml(prov, puesto, man.get('version_config', ''), perfil)
            nombres = d.jugadores.drop_duplicates('jugador_id').set_index('jugador_id').nombre
            cA, cB, cC = st.columns([3, 1, 1])
            if st.session_state.get('ref') not in r.index:
                st.session_state.pop('ref', None)
            ref_i = cA.selectbox('Jugador de referencia', r.index, format_func=lambda i: etiqueta(r.loc[i]), key='ref')
            misma = cB.toggle('Solo su liga', value=False)
            n = cC.number_input('Cuántos', 5, 30, 10)
            ref = (r.loc[ref_i].jugador, r.loc[ref_i].get('liga', liga), temp)
            if ref not in mi.X.index:
                st.warning('Este jugador tiene demasiadas estadísticas sin dato para compararlo.')
            else:
                par = SIM.parecidos_indicadores(mi, ref, n=int(n), W=W, misma_liga=misma, pesos=pw)
                par['nombre'] = par.jugador.map(nombres).fillna(par.jugador)
                # criterio del club de cada estadística, para leer "en qué se parecen"
                crit = (d.indicadores[d.indicadores.puesto == puesto].drop_duplicates('indicador')
                        .set_index('indicador').criterio_id.map(lambda c: cat.get(c, {'nombre': c})['nombre']))
                par['coinciden_en'] = par.coinciden_en.map(
                    lambda t: ' · '.join(f'{x} ({crit.get(x, "")})' for x in t.split(', ')))
                st.dataframe(par[['nombre', 'liga', 'similaridad', 'coinciden_en', 'sin_dato']],
                             hide_index=True, width='stretch',
                             column_config={'nombre': 'Jugador', 'liga': 'Liga',
                                            'similaridad': st.column_config.ProgressColumn(
                                                'Similaridad', min_value=-1, max_value=1, format='%.2f'),
                                            'coinciden_en': 'Más coinciden en (estadística y su criterio)',
                                            'sin_dato': st.column_config.NumberColumn(
                                                'Estadísticas sin dato', help='Cuentan como la mediana del grupo.')})
                val_txt = ('' if np.isnan(info['top1_crudo']) else
                           f" Validación: se encuentra a sí mismo en otro torneo el {info['top1_metrica']:.0%} "
                           f"de las veces con la métrica y el {info['top1_crudo']:.0%} sin ella "
                           f"({info['pares']} jugadores con dos torneos o temporadas).")
                st.caption(f'{mi.X.shape[1]} estadísticas, ponderadas por el perfil. ' + (
                    'Con métrica aprendida: lo que en un mismo jugador cambia de un torneo a otro pesa menos.'
                    if W is not None else 'Sin métrica aprendida: no mejora en este puesto, o no hay '
                    'jugadores en dos torneos o temporadas para aprenderla.') + val_txt)

            st.subheader(f'Arquetipos de {puesto}')
            if val is None:
                st.info(f'Hay {len(m.X)} jugadores comparables en {puesto}: no alcanzan para buscar arquetipos.')
            else:
                k1, k2, k3, k4 = st.columns(4)
                k1.metric('Grupos', val['k'])
                k2.metric('Separación (silueta)', f"{val['silueta']:.2f}",
                          help=f"Referencia nula (p95): {val['silueta_nula_p95']:.2f}. Hay que superarla.")
                k3.metric('Estabilidad (ARI)', f"{val['estabilidad_ari']:.2f}", help='Mínimo 0,75.')
                k4.metric('¿Fiables?', 'Sí' if val['fiable'] else 'No')
                if val['fiable']:
                    st.dataframe(a.describir({c: cat[c]['nombre'] for c in m.X.columns}), hide_index=True, width='stretch')
                    if ref in a.etiquetas.index:
                        st.caption(f'El jugador de referencia está en el arquetipo {a.etiquetas[ref]}.')
                else:
                    st.info('Con estos datos no hay arquetipos fiables: los grupos no separan más que una nube '
                            'sin estructura, o cambian al remuestrear. No se muestran para no inventarlos.')

# ---------------------------------------------------------------- cobertura
if 'cobertura' in tabs:
    with tabs['cobertura']:
        st.header('Qué parte de cada perfil mide cada proveedor')
        st.caption('Peso del vector del club en criterios que el proveedor mide, aproxima o no mide (§4.10). '
                   'Sale de la configuración, no de los datos.')
        cob = D.cobertura_perfiles()
        st.dataframe(cob, hide_index=True, width='stretch',
                     column_config={c: st.column_config.NumberColumn(c, format='percent')
                                    for c in cob.columns if '·' in c})
