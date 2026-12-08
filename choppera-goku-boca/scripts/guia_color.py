"""Genera GUIA_ARMADO.md de la version por color a partir de reporte.json.
Uso: python3 -I guia_color.py REPORTE_JSON SALIDA_MD NOMBRE_3MF CARPETA_PIEZAS PREFIJO_RENDERS"""
import sys, json
R = json.load(open(sys.argv[1])); out = sys.argv[2]; p3 = sys.argv[3]; carpeta = sys.argv[4]; rp = sys.argv[5]
P = R['piezas']; V = R['validacion']; E = R['escudo']; prm = R['parametros']
FIL = ['blanco', 'piel', 'azul', 'amarillo', 'negro']
col = lambda c: {1: 'blanco', 2: 'piel', 3: 'azul', 4: 'amarillo', 5: 'negro'}[c]
por_color = {}
for p in P: por_color[col(p['color'])] = por_color.get(col(p['color']), 0) + 1
def como(p):
    if p['tipo'] == 'estructural':
        return 'base de todo' if p['nombre'] == 'cuerpo' else 'pernos + pegamento'
    if p['tipo'] == 'parche': return 'a presión (+ gota de pegamento)'
    return 'a presión'
L = []
L.append('# Choppera Goku x Boca: una pieza por color\n')
L.append('Cada pieza sale de **un solo filamento**: no hay cambios de color ni purga, salvo en el escudo. Las piezas encastran y arman la figura completa.\n')
L.append('- Proyecto Bambu Studio / OrcaSlicer: `%s`. Tiene una placa por color, y cada objeto ya trae asignado su filamento.' % p3)
L.append('- Un 3MF por pieza: carpeta `%s/`, con el número de la tabla.' % carpeta)
L.append('- Renders: `%s_*.png` (armado, explotado por color, detalle de incrustaciones y de pernos).' % rp)
L.append('- Datos completos: `%s/reporte.json`.\n' % carpeta)
L.append('Medidas con el vaso provisorio (boca Ø85, base Ø70, alto 140 mm): **245 mm de alto**, escala ×%.2f.\n' % R['escala'][0])
L.append('**%d piezas** en total: %s.\n' % (len(P), ', '.join('%d %s' % (v, k) for k, v in por_color.items())))
L.append('## Piezas\n')
L.append('| # | Pieza | Color | Medidas impresas (mm) | Orientación de impresión | Soportes | Placa | Cómo va |')
L.append('|---|---|---|---|---|---|---|---|')
for p in P:
    m = p['medidas_mm']
    L.append('| %d | %s | %s | %.0f × %.0f × %.0f | %s | %s | %s | %s |' % (p['num'], p['nombre'].replace('_', ' '), col(p['color']), m[0], m[1], m[2],
             p['orientacion'], p['soportes'], p.get('placa', ''), como(p)))
L.append('\nTodas las piezas entran en la cama de la P2S (256 × 256 × 256 mm).\n')
L.append('### Cómo leer los nombres')
L.append('- Las **estructurales** se nombran por lo que son: cuerpo, cara, pelo, manos y suelas.')
L.append('- Las **incrustaciones** se nombran por color, zona y lado, mirando la figura de frente: izquierda es la izquierda de la imagen.\n')
L.append('## Impresión\n')
L.append('- **Una placa por color.** Cargá ese filamento y mandá la placa. Ninguna placa mezcla colores, así que no hay torre de purga.')
L.append('- **Escudo (pieza %d).** Es la única pieza con cambio de color: base azul de %.1f mm y relieve amarillo de %.1f mm arriba.' % (
    [p for p in P if p['tipo'] == 'parche'][0]['num'], E['espesor_base_mm'], E['relieve_mm']))
L.append('  - Se imprime **acostada sobre la base**. El 3MF ya trae el cambio a amarillo a **%.2f mm** de altura.' % E['cambio_color_altura_mm'])
L.append('  - Si tu versión del laminador no lo toma, agregalo a mano: en la vista de capas, en la primera capa arriba de %.2f mm, usá "cambiar filamento".' % E['cambio_color_altura_mm'])
L.append('  - Lleva cambio de color porque las letras CABJ y las estrellas tienen trazos de menos de 1 mm: como incrustaciones sueltas no se pueden imprimir ni encastrar.')
L.append('- **Material.** PLA o PETG, 0.2 mm de capa. Usá 0.12 mm en las piezas chicas de letras si querés bordes más finos.')
L.append('- **Incrustaciones.** Van con la cara vista arriba o abajo, según la columna "Orientación".')
L.append('  - Si la cara vista queda abajo, una placa texturada le da buena terminación.')
L.append('  - Usá borde (brim) de 3 mm en las piezas chicas.\n')
L.append('## Orden de armado\n')
L.append('El orden es el inverso del desarme que se calculó: cada pieza entra por un solo lado, sin trabarse con las que ya están puestas.\n')
L.append('**Probá todo en seco antes de pegar.**\n')
n = 1
for d in R['desarme'][::-1]:
    pass
st = [p for p in P if p['tipo'] == 'estructural']
dirs = {d['pieza']: d['sale_hacia'] for d in R['desarme']}
inv = {'+X': 'desde la derecha (de la imagen)', '-X': 'desde la izquierda', '+Y': 'desde atrás', '-Y': 'desde adelante', '+Z': 'desde arriba', '-Z': 'desde abajo'}
L.append('%d. **%s (pieza %d)**: es la base y lleva el fondo del hueco del vaso.' % (n, st[0]['nombre'].replace('_', ' '), st[0]['num'])); n += 1
for p in st[1:]:
    pins = [q for q in R['pernos'] if q['a'] == p['nombre']]
    L.append('%d. **%s (pieza %d)**: entra %s. %s Pegamento en la junta.' % (n, p['nombre'].replace('_', ' '), p['num'], inv[dirs[p['nombre']]],
             ('Se guía con %d perno(s) Ø%.1f de %s.' % (len(pins), pins[0]['diametro'], ', '.join(sorted(set(q['de'].replace('_', ' ') for q in pins))))) if pins else 'Sin pernos (no hay espesor): apoyala en su asiento.'))
    n += 1
pp = [p for p in P if p['tipo'] == 'parche'][0]
L.append('%d. **Escudo (pieza %d)**: a presión en su bolsillo del pecho, con las estrellas hacia arriba. La forma entra en una sola posición.' % (n, pp['num'])); n += 1
L.append('%d. **Incrustaciones (piezas %d a %d)**: a presión, de la más grande a la más chica (el orden de la tabla).' % (n, min(p['num'] for p in P if p['tipo'] == 'incrustacion'), max(p['num'] for p in P if p['tipo'] == 'incrustacion')))
L.append('    - Cada una entra derecha en su rebaje, con la cara de color hacia afuera.')
L.append('    - Las que tienen letras o partes separadas (XENEIZE, 12, cordones) van unidas por un puente oculto por debajo: entran de una sola vez.')
L.append('    - Si alguna queda floja, una gota de cianoacrilato en el fondo del rebaje.\n')
L.append('### Pegamento y uso')
L.append('- Para las estructurales: epoxi de 5 minutos o cianoacrilato en gel. Antes de usar la choppera, esperá 24 h de curado.')
L.append('- El vaso de acero va suelto en el hueco. No es apta para lavavajillas.\n')
L.append('## Encastres y medidas\n')
L.append('- **Incrustaciones**')
L.append('  - Rebaje de %.1f mm de profundidad.' % prm['inlay_prof'])
L.append('  - Holgura de %.2f mm por lado, a presión.' % prm['juego'])
L.append('  - Ancho mínimo de %.1f mm: los trazos más finos se engrosaron hasta ese ancho.' % prm['ancho_min'])
L.append('  - Puentes ocultos de %.1f × %.1f mm, %.1f mm por debajo de la superficie.' % (prm['puente_ancho'], prm['puente_alto'], prm['inlay_prof']))
L.append('- **Piezas estructurales**')
L.append('  - Holgura de %.2f mm por lado.' % prm['juego'])
L.append('  - Pernos de Ø%.1f mm y %.0f mm de largo, con punta achaflanada.' % (prm['perno_d'], prm['perno_largo']))
L.append('  - Agujeros con %.1f mm de holgura radial y al menos 1.6 mm de pared alrededor.' % prm['perno_holgura'])
L.append('  - Con dos pernos por unión, cada pieza entra en una sola posición.')
L.append('- **Pared alrededor del vaso:** al menos %.1f mm, para que debajo de un rebaje queden ≥ %.1f mm.\n' % (prm['pared_color'], prm['pared_color'] - prm['inlay_prof'] - prm['juego']))
L.append('## Validación (automática, en `reporte.json`)\n')
L.append('- Piezas no estancas: %s.' % (', '.join(V['piezas_no_estancas']) or 'ninguna'))
L.append('- Interferencias de más de 0.05 mm³ entre piezas: %s.' % (('; '.join('%s/%s %.2f mm³' % tuple(x) for x in V['interferencias'])) or 'ninguna'))
L.append('- Juego mínimo medido entre piezas vecinas: %s mm.' % V['juego_min_mm'].get('minimo'))
L.append('  - Son astillas de contacto en bordes curvos, del orden de una décima de mm³: el juego de 0.12 mm y una pasada de lija las absorbe.')
L.append('- Volumen de la figura: %.1f cm³.' % V['volumen_figura_cm3'])
L.append('- Volumen de las piezas: %.1f cm³.' % V['volumen_piezas_cm3'])
L.append('- Huecos de juego: %.2f cm³.' % V['huecos_de_juego_cm3'])
L.append('- Material fuera de la figura (escudo saliente y pernos): %.2f cm³.\n' % V['material_fuera_de_la_figura_cm3'])
L.append('## Regenerar\n')
L.append('```\nscripts/regenerar.sh --alto-max 245 --por-color --suavizado 1.0 -o choppera_goku_boca_por_color.3mf\npython3 -I scripts/render_color.py choppera_goku_boca_por_color/armado.pkl renders/por_color\npython3 -I scripts/guia_color.py choppera_goku_boca_por_color/reporte.json GUIA_ARMADO.md choppera_goku_boca_por_color.3mf choppera_goku_boca_por_color renders/por_color\n```\n')
L.append('Las opciones están comentadas en `scripts/regenerar.sh`: medidas del vaso, `--caras`, `--juego`, `--inlay-prof`, `--perno-d`, etc.\n')
L.append('Las versiones anteriores siguen en la carpeta:')
L.append('- `choppera_goku_boca_vaso-provisorio.3mf`: una sola pieza, multicolor con AMS.')
L.append('- `choppera_goku_boca_partes.3mf`: 3 piezas multicolor (guía en `GUIA_ARMADO_3_partes.md`).')
open(out, 'w').write('\n'.join(L) + '\n')
print('escrito', out)
