"""analysis/gen_doc_metricas.py: el documento del gerente se genera desde config/
y nunca deja un marcador sin rellenar."""
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location('gen_doc', RAIZ / 'analysis' / 'gen_doc_metricas.py')
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)


def test_documento_completo():
    ctx = gen.contexto()
    texto = gen.rellenar(gen.CUERPO.read_text(encoding='utf-8'), ctx['valores']) + gen.anexo(ctx)
    assert '{{' not in texto and '<!--' not in texto
    assert texto.count('\n#### `') == 54
    # los umbrales salen de la config, no del texto
    p = gen.carga('derivadas_sics.yaml')['parametros']
    assert f"por delante de los [{p['central_fuera_x']:g} m]" in texto


def test_marcador_desconocido_falla():
    import pytest
    with pytest.raises(SystemExit, match='desconocidos'):
        gen.rellenar('hola {{no_existe}}', {})
