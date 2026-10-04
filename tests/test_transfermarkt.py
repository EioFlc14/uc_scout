"""Transfermarkt (§5.14) sin red: lectura de dos páginas guardadas el 2026-10-04
(búsqueda y perfil de Azarías Londoño), reglas de enlace y caché."""
import datetime
import json
from pathlib import Path

import pandas as pd
import pytest

from uc_scout import mercado
from uc_scout.ingest import transfermarkt as T

FIX = Path(__file__).parent / 'fixtures' / 'transfermarkt'
BUSQ = (FIX / 'busqueda_londono.html').read_text(encoding='utf-8')
PERF = (FIX / 'perfil_860998.html').read_text(encoding='utf-8')


class SinRed(T.Cliente):
    """Sirve las páginas guardadas; cualquier otra URL es un error."""
    def _get(self, url):
        self.peticiones += 1
        if 'schnellsuche' in url:
            return BUSQ
        if url.endswith('/860998'):
            return PERF
        raise AssertionError(f'URL inesperada: {url}')


def test_valor_de_mercado():
    assert T.valor_eur('1,00 mill. € Última revisión: 03/06/2026') == 1_000_000
    assert T.valor_eur('350 mil €') == 350_000
    assert T.valor_eur('12,50 mill. €') == 12_500_000
    assert T.valor_eur('-') is None and T.valor_eur(None) is None


def test_lee_la_busqueda():
    assert T.leer_busqueda(BUSQ) == [{'tm_id': 860998, 'nombre': 'Azarías Londoño',
                                      'club': 'CD Universidad Católica', 'edad': 25, 'valor_eur': 1e6}]


def test_lee_el_perfil():
    p = T.leer_perfil(PERF)
    assert p == {'nombre': 'Azarías Londoño', 'nombre_completo': 'Azarias Emmanuel Londoño González',
                 'fecha_nacimiento': '2001-06-21', 'altura_cm': 185, 'nacionalidad': 'Panamá',
                 'posicion': 'Delantero - Delantero centro', 'pie': 'derecho', 'agente': 'AREA SPORT TEAM',
                 'club': 'CD Universidad Católica', 'fichado': '2026-01-21', 'contrato_hasta': '2026-12-31',
                 'cedido_por': 'Alianza FC Panama', 'valor_eur': 1e6, 'valor_fecha': '2026-06-03'}


def test_reglas_de_enlace():
    c = T.leer_busqueda(BUSQ)
    assert T.nombre_compatible('Azarías Londoño', 'LONDONO', 'AZARIAS')
    assert not T.nombre_compatible('Azarías Londoño', 'LONDONO', 'BRAYAN')
    assert T.enlazar(c, 'LONDONO', 'AZARIAS', 2001, 2026)[1] == 'auto'
    assert T.enlazar(c, 'LONDONO', 'AZARIAS', 1995, 2026)[1] == 'sin_enlace'    # edad incompatible
    assert T.enlazar(c, 'LONDONO', 'AZARIAS', None, 2026)[1] == 'auto'          # sin año, decide el nombre
    gemelo = {**c[0], 'tm_id': 1, 'club': 'Otro FC'}
    assert T.enlazar(c + [gemelo], 'LONDONO', 'AZARIAS', 2001, 2026)[1] == 'conflicto'
    # con el club se desempata
    assert T.enlazar(c + [gemelo], 'LONDONO', 'AZARIAS', 2001, 2026, 'UNIVERSIDAD CATOLICA')[0]['tm_id'] == 860998


def test_cache_evita_la_red(tmp_path, monkeypatch):
    cl = T.Cliente(cache_dir=tmp_path, pausa_s=0)
    url = 'https://www.transfermarkt.es/-/profil/spieler/860998'
    cl._ruta(url).write_text(PERF, encoding='utf-8')
    cl._ruta(url).with_suffix('.json').write_text(
        json.dumps({'url': url, 'fecha': datetime.datetime.now().isoformat()}), encoding='utf-8')

    def sin_red(*a, **k):
        raise AssertionError('no debía pedir a la red')
    monkeypatch.setattr('urllib.request.urlopen', sin_red)
    assert cl.perfil(860998)['valor_eur'] == 1e6 and cl.peticiones == 0
    # caducada: ahora sí pediría
    cl._ruta(url).with_suffix('.json').write_text(json.dumps({'url': url, 'fecha': '2020-01-01T00:00:00'}))
    with pytest.raises(AssertionError, match='no debía'):
        cl.perfil(860998)


def test_enriquecer_y_manual():
    jug = pd.DataFrame([{'jugador_id': '67586', 'nombre': 'LONDONO AZARIAS', 'apellido': 'LONDONO',
                         'nombre_pila': 'AZARIAS', 'equipo': 'UNIVERSIDAD CATOLICA', 'anio_nacimiento': 2001}])
    out = mercado.enriquecer(jug, 'sics', SinRed(pausa_s=0), 2026, manual={})
    r = out.iloc[0]
    assert (r.metodo, r.tm_id, r.nombre, r.nombre_tm) == ('auto', 860998, 'LONDONO AZARIAS', 'Azarías Londoño')
    assert r.cedido_por == 'Alianza FC Panama'
    imp = {'impedir': [{'proveedor': 'sics', 'jugador': '67586', 'tm_id': 860998}]}
    assert mercado.enriquecer(jug, 'sics', SinRed(pausa_s=0), 2026, manual=imp).metodo.item() == 'sin_enlace'
    frz = {'forzar': [{'proveedor': 'sics', 'jugador': '67586', 'tm_id': 860998, 'nota': 'a mano'}]}
    assert mercado.enriquecer(jug, 'sics', SinRed(pausa_s=0), 2026, manual=frz).metodo.item() == 'manual'


def test_nombres_de_wyscout():
    ape, nom = mercado.nombres(pd.Series({'nombre': 'A. Londoño'}), 'wyscout')
    assert (ape, nom) == ('Londoño', 'A')
