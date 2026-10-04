"""Enriquecimiento de mercado con Transfermarkt (§1 punto 3, §5.14).

Para cada jugador de data/processed/<proveedor>_jugadores.parquet: busca en
Transfermarkt, decide el enlace con las reglas de `ingest.transfermarkt.enlazar`
y, si es único, pide su perfil. Escribe data/processed/mercado.parquet, una fila
por proveedor × jugador, con el enlace (auto | manual | conflicto | sin_enlace)
y los datos de mercado. El dashboard lo lee para los filtros de costo, edad y
pie, y para la ficha (contrato, agente, cesión).

Correcciones manuales en config/maestra_manual.yaml, sección `transfermarkt`:
    transfermarkt:
      forzar:  [{proveedor: sics, jugador: "67586", tm_id: 860998, nota: "..."}]
      impedir: [{proveedor: sics, jugador: "67586", tm_id: 123, nota: "..."}]

Cada jugador cuesta dos peticiones (búsqueda y perfil) a `pausa_s` segundos,
salvo lo que ya esté en caché. Un club entero son unos minutos; una liga, más.

Uso:  uv run python -m uc_scout.mercado [--proveedor sics] [--equipo TEXTO] [--limite N]
"""
import argparse
import datetime
import json
from pathlib import Path

import pandas as pd
import yaml

from uc_scout.ingest.transfermarkt import Cliente, enlazar
from uc_scout.maestra import mismo_equipo, plegar
from uc_scout.rutas import CONFIG, PROCESSED


def _manual() -> dict:
    with open(CONFIG / 'maestra_manual.yaml', encoding='utf-8') as f:
        return (yaml.safe_load(f) or {}).get('transfermarkt') or {}


def nombres(fila: pd.Series, proveedor: str) -> tuple[str, str]:
    """(apellido, nombre de pila) del jugador. Wyscout solo da "A. Londoño":
    el nombre de pila es la inicial."""
    if proveedor == 'sics' and pd.notna(fila.get('apellido')):
        return fila.apellido, fila.nombre_pila
    partes = str(fila.nombre).replace('.', '. ').split()
    ini = next((p for p in partes if p.endswith('.')), '')
    ape = ' '.join(p for p in partes if not p.endswith('.'))
    return ape, ini.rstrip('.')


def _tm(perfil: dict) -> dict:
    """El nombre de Transfermarkt va aparte: no pisa al nuestro."""
    return {('nombre_tm' if k == 'nombre' else k): v for k, v in perfil.items()}


def enriquecer(jugadores: pd.DataFrame, proveedor: str, cliente: Cliente, anio_ref: int,
               manual: dict | None = None) -> pd.DataFrame:
    manual = _manual() if manual is None else manual
    forzar = {(f['proveedor'], str(f['jugador'])): f for f in manual.get('forzar') or []}
    impedir = {(i['proveedor'], str(i['jugador']), int(i['tm_id'])) for i in manual.get('impedir') or []}
    filas = []
    for _, j in jugadores.iterrows():
        jid = str(j.jugador_id)
        base = {'proveedor': proveedor, 'jugador': jid, 'nombre': j.nombre}
        if (proveedor, jid) in forzar:
            f = forzar[(proveedor, jid)]
            filas.append({**base, **_tm(cliente.perfil(f['tm_id'])), 'metodo': 'manual', 'evidencia': f.get('nota')})
            continue
        ape, nom = nombres(j, proveedor)
        # sin tildes ni apóstrofos: "JOSE' FAJARDO" no devuelve nada
        consulta = plegar(f"{nom.split()[0] if len(nom) > 1 else ''} {ape.split()[0]}").strip()
        cands = [c for c in cliente.buscar(consulta) if (proveedor, jid, c['tm_id']) not in impedir]
        anio = j.get('anio_nacimiento')
        elegido, metodo, evid = enlazar(cands, ape, nom, int(anio) if pd.notna(anio) else None,
                                        anio_ref, j.get('equipo'))
        fila = {**base, 'metodo': metodo, 'evidencia': evid, 'consulta': consulta}
        if elegido is not None:
            fila.update(_tm(cliente.perfil(elegido['tm_id'])))
            # club distinto al nuestro: no invalida (traspasos), pero se anota
            if j.get('equipo') and fila.get('club') and not mismo_equipo(fila['club'], j.equipo):
                fila['evidencia'] += f" · club en Transfermarkt: {fila['club']}"
        filas.append(fila)
    return pd.DataFrame(filas)


def ejecutar(proveedores=('sics', 'wyscout'), carpeta: Path = PROCESSED, equipo: str | None = None,
             limite: int | None = None, cliente: Cliente | None = None) -> pd.DataFrame:
    cliente = cliente or Cliente()
    anio = datetime.date.today().year
    partes = []
    for prov in proveedores:
        p = carpeta / f'{prov}_jugadores.parquet'
        if not p.exists():
            continue
        j = pd.read_parquet(p)
        if equipo and 'equipo' in j:
            j = j[j.equipo.fillna('').str.contains(equipo, case=False)]
        if limite:
            j = j.head(limite)
        partes.append(enriquecer(j, prov, cliente, anio))
    out = pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()
    if len(out):
        destino = carpeta / 'mercado.parquet'
        if destino.exists():                                  # acumula: no borra lo ya enriquecido
            prev = pd.read_parquet(destino)
            clave = set(zip(out.proveedor, out.jugador))
            prev = prev[[k not in clave for k in zip(prev.proveedor, prev.jugador)]]
            out = pd.concat([prev, out], ignore_index=True)
        out.to_parquet(destino, index=False)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--proveedor', choices=['sics', 'wyscout'], action='append')
    ap.add_argument('--equipo', help='solo jugadores cuyo equipo contenga este texto')
    ap.add_argument('--limite', type=int)
    a = ap.parse_args()
    cl = Cliente()
    out = ejecutar(tuple(a.proveedor or ('sics', 'wyscout')), equipo=a.equipo, limite=a.limite, cliente=cl)
    print(json.dumps({'jugadores': len(out), 'enlace': out.metodo.value_counts().to_dict() if len(out) else {},
                      'peticiones_a_la_red': cl.peticiones}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
