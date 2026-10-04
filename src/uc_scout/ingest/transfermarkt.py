"""Transfermarkt: datos de mercado de un jugador, por scraping propio con caché (§5.14).

Lo único que toca la red es `Cliente._get`: respeta una pausa mínima entre
peticiones y guarda cada página en data/raw/transfermarkt/ con su fecha; mientras
no venza el TTL (config/transfermarkt.yaml), se lee de la caché. Lo demás —leer
el HTML y decidir el enlace— trabaja sobre texto y se prueba sin red.

  buscar(consulta)  → candidatos: tm_id, nombre, club, edad, valor
  perfil(tm_id)     → ficha: nacimiento, altura, pie, agente, club, contrato,
                      cesión, valor de mercado y su fecha
  enlazar(...)      → el candidato que encaja con un jugador nuestro, o por qué no

Uso:  uv run python -m uc_scout.ingest.transfermarkt "Azarias Londono" [--anio 2001]
"""
import argparse
import datetime
import hashlib
import json
import re
import time
from functools import cache
from pathlib import Path
from urllib.parse import quote_plus

import yaml
from bs4 import BeautifulSoup

from uc_scout.maestra import plegar
from uc_scout.rutas import CONFIG, RAW


@cache
def config() -> dict:
    with open(CONFIG / 'transfermarkt.yaml', encoding='utf-8') as f:
        return yaml.safe_load(f)


# ------------------------------------------------------------------ red + caché

class Cliente:
    def __init__(self, cache_dir: Path = RAW / 'transfermarkt', pausa_s: float | None = None,
                 ttl_dias: float | None = None):
        c = config()
        self.cache = Path(cache_dir)
        self.pausa = c['pausa_s'] if pausa_s is None else pausa_s
        self.ttl = datetime.timedelta(days=c['ttl_dias'] if ttl_dias is None else ttl_dias)
        self._ultima = 0.0
        self.peticiones = 0

    def _ruta(self, url: str) -> Path:
        return self.cache / (hashlib.sha1(url.encode()).hexdigest()[:16] + '.html')

    def _get(self, url: str) -> str:
        p, meta = self._ruta(url), self._ruta(url).with_suffix('.json')
        if p.exists() and meta.exists():
            m = json.loads(meta.read_text(encoding='utf-8'))
            if datetime.datetime.now() - datetime.datetime.fromisoformat(m['fecha']) < self.ttl:
                return p.read_text(encoding='utf-8')
        import urllib.request
        espera = self.pausa - (time.monotonic() - self._ultima)
        if espera > 0:
            time.sleep(espera)
        c = config()
        req = urllib.request.Request(url, headers={'User-Agent': c['user_agent'], 'Accept-Language': c['idioma']})
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode('utf-8', errors='replace')
        self._ultima = time.monotonic()
        self.peticiones += 1
        self.cache.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding='utf-8')
        meta.write_text(json.dumps({'url': url, 'fecha': datetime.datetime.now().isoformat(timespec='seconds')}),
                        encoding='utf-8')
        return html

    def buscar(self, consulta: str) -> list[dict]:
        url = f"{config()['dominio']}/schnellsuche/ergebnis/schnellsuche?query={quote_plus(consulta)}"
        return leer_busqueda(self._get(url))

    def perfil(self, tm_id: int | str) -> dict:
        # el slug del nombre en la URL no hace falta: el sitio redirige por el id
        url = f"{config()['dominio']}/-/profil/spieler/{tm_id}"
        return {'tm_id': int(tm_id), **leer_perfil(self._get(url))}


# ------------------------------------------------------------------ lectura del HTML

def valor_eur(texto: str | None) -> float | None:
    """'1,00 mill. €' → 1_000_000 · '350 mil €' → 350_000 · '-' → None."""
    if not texto:
        return None
    m = re.search(r'([\d.,]+)\s*(mill\.|mil)?\s*€', texto)
    if not m:
        return None
    n = float(m.group(1).replace('.', '').replace(',', '.'))
    return n * {'mill.': 1e6, 'mil': 1e3}.get(m.group(2), 1)


def _fecha(texto: str | None) -> str | None:
    m = re.search(r'(\d{2})/(\d{2})/(\d{4})', texto or '')
    return f'{m.group(3)}-{m.group(2)}-{m.group(1)}' if m else None


def leer_busqueda(html: str) -> list[dict]:
    b = BeautifulSoup(html, 'html.parser')
    out = []
    for tr in b.select('table.items > tbody > tr'):
        a = tr.select_one('a[href*="/profil/spieler/"]')
        if a is None:
            continue
        tds = [td.get_text(' ', strip=True) for td in tr.find_all('td', recursive=False)]
        club = tr.select_one('a[href*="/verein/"]')
        edad = next((t for t in tds if re.fullmatch(r'\d{2}', t)), None)
        out.append({'tm_id': int(re.search(r'/spieler/(\d+)', a['href']).group(1)),
                    'nombre': a.get('title') or a.get_text(strip=True),
                    'club': club.get('title') if club else None,
                    'edad': int(edad) if edad else None,
                    'valor_eur': valor_eur(next((t for t in tds if '€' in t), None))})
    return out


def leer_perfil(html: str) -> dict:
    b = BeautifulSoup(html, 'html.parser')
    info = {}
    t = b.select_one('.info-table')
    if t is not None:
        for l, v in zip(t.select('.info-table__content--regular'), t.select('.info-table__content--bold')):
            info[l.get_text(' ', strip=True).rstrip(':')] = v.get_text(' ', strip=True)
    h1 = b.select_one('h1')
    nombre = re.sub(r'^#\d+\s*', '', h1.get_text(' ', strip=True)) if h1 else None
    mv = b.select_one('.data-header__market-value-wrapper')
    mv_txt = mv.get_text(' ', strip=True) if mv else None
    alt = re.search(r'(\d),(\d{2})', info.get('Altura', ''))
    return {
        'nombre': nombre,
        'nombre_completo': info.get('Nombre en país de origen') or info.get('Nombre completo'),
        'fecha_nacimiento': _fecha(info.get('F. Nacim./Edad')),
        'altura_cm': int(alt.group(1)) * 100 + int(alt.group(2)) if alt else None,
        'nacionalidad': info.get('Nacionalidad'),
        'posicion': info.get('Posición'),
        'pie': (info.get('Pie') or '').lower() or None,
        'agente': info.get('Agente') or None,
        'club': info.get('Club actual'),
        'fichado': _fecha(info.get('Fichado')),
        'contrato_hasta': _fecha(info.get('Contrato hasta')),
        'cedido_por': info.get('Prestado de'),
        'valor_eur': valor_eur(mv_txt),
        'valor_fecha': _fecha(mv_txt.split('Última revisión')[-1]) if mv_txt and 'Última revisión' in mv_txt else None,
    }


# ------------------------------------------------------------------ enlace

def nombre_compatible(tm_nombre: str, apellido: str, nombre: str) -> bool:
    """'Azarías Londoño' ↔ apellido LONDONO, nombre AZARIAS: el primer apellido
    está en el nombre de Transfermarkt y la inicial del primer nombre coincide."""
    t = plegar(tm_nombre).split()
    ape, nom = plegar(apellido).split(), plegar(nombre).split()
    return bool(t and ape and nom) and ape[0] in t[1:] + t[:1] and t[0][0] == nom[0][0]


def enlazar(candidatos: list[dict], apellido: str, nombre: str, anio_nacimiento: int | None,
            anio_referencia: int, club: str | None = None) -> tuple[dict | None, str, str]:
    """Elige el candidato de la búsqueda que es nuestro jugador.

    Devuelve (candidato, metodo, evidencia): `auto` si queda uno, `conflicto` si
    quedan varios, `sin_enlace` si ninguno. La edad de la búsqueda se contrasta
    con el año de nacimiento, si lo tenemos.
    """
    tol = config()['enlace']['tolerancia_anio']
    ok = [c for c in candidatos if nombre_compatible(c['nombre'], apellido, nombre)]
    if anio_nacimiento and ok:
        ok = [c for c in ok if c['edad'] is None
              or abs((anio_referencia - c['edad']) - anio_nacimiento) <= tol + 1]   # +1: el cumpleaños
    if len(ok) > 1 and club:
        from uc_scout.maestra import mismo_equipo
        mismo = [c for c in ok if c['club'] and mismo_equipo(c['club'], club)]
        ok = mismo or ok
    if len(ok) == 1:
        return ok[0], 'auto', f"búsqueda: {ok[0]['nombre']} · {ok[0]['club']}"
    if ok:
        return None, 'conflicto', 'candidatos ' + ', '.join(f"{c['tm_id']} ({c['club']})" for c in ok)
    return None, 'sin_enlace', f'{len(candidatos)} resultados, ninguno compatible'


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('consulta')
    ap.add_argument('--perfil', action='store_true', help='pedir además el perfil del primero')
    a = ap.parse_args()
    cl = Cliente()
    cands = cl.buscar(a.consulta)
    print(json.dumps(cands, ensure_ascii=False, indent=2))
    if a.perfil and cands:
        print(json.dumps(cl.perfil(cands[0]['tm_id']), ensure_ascii=False, indent=2))
    print(f'peticiones a la red: {cl.peticiones}')


if __name__ == '__main__':
    main()
