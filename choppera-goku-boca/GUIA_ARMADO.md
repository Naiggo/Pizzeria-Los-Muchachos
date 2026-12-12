# Choppera Goku x Boca, versión 4 (correcciones de la auditoría)

## Qué cambió respecto de la v3 (auditoría `Auditoria_choppera.pdf`)

| # auditoría | Punto | En esta versión |
|---|---|---|
| 1 | Juntas dentadas (vóxeles) | No aplica: esa era la versión de cortes por vóxeles. Acá la figura es una sola pieza y las únicas juntas son las puntas del pelo, cortadas con planos rectos. |
| 2 | Holgura muy justa | Los agujeros ahora son 0.35 mm más anchos que la espiga (antes 0.30 mm, con un perno fijo de Ø3). Se cambia con `--tol-espiga`. |
| 3 | Pernos cortos impresos con la pieza | Reemplazados por **espigas sueltas Ø5 mm**: agujero de 7 mm a cada lado, a 3 mm o más del borde, 2 por punta donde entran (así cada punta entra en una sola posición). Se imprimen acostadas (`07_espigas.3mf`). |
| 4 | Bordes de color en zigzag y puntitos | La franja tiene una sola altura en toda la vuelta (z 85.6 a 96.0 mm) y la malla se partió justo en esos planos: borde recto, como "Height range". Las islas de color de menos de 2.5 mm² toman el color de alrededor, como "Gap fill". |
| 5, 6 | Mechón rugoso y bulto en el ojo | No aparecen en este modelo (ver `renders/v4_primer_plano_cara.png`). |
| 7 | Manos y suelas separadas | No aplica: van unidas al cuerpo. |
| 4 (hueco) | Hueco Ø101.5 a 102 mm, pared ≥ 3 mm | Hueco Ø101.5 mm; pared mínima 3.5 mm. Ningún agujero de espiga llega al hueco. |
| prueba | Test de encastre | `00_prueba_encastre.3mf`: taco con 5 agujeros (holgura 0.25 / 0.30 / 0.35 / 0.40 / 0.45 mm, 1 a 5 muescas) y una espiga. |

Si en la prueba la espiga entra mejor en otro agujero que el de 3 muescas (0.35), regenerá con ese valor en `--tol-espiga`.

La choppera ahora mide 236 mm de ancho (ya no sobresalen los pernos): queda más lugar para la torre de purga.

---

# Versión 3 (Meshy + escudo y espalda de Boca)

Es la misma figura de la versión 2: el modelo, la textura y la separación en colores son de Meshy.
Lo nuevo de esta versión es la camiseta:
- **Textura de Meshy con la camiseta de Boca:** azul con la franja amarilla en el pecho y en la espalda.
  Meshy no escribe texto bien: en la espalda puso "CABJ 9" y, en otro intento, "GOKO". Por eso el texto se pinta aparte.
- **Espalda pintada encima (`scripts/pintura_boca_v2.py`):** GOKU, el 9 y LA 12, en amarillo, con la tipografía de la camiseta (Teko).
  - GOKU: 25 × 9 mm. El 9: 15 × 28 mm. LA 12: 16 × 6 mm.
  - El 9 cruza la franja: la parte que cae sobre la franja va en azul, como en la camiseta real.
- **Escudo:** el escudo que inventó Meshy se reemplazó por el escudo CABJ vectorial (`scripts/escudo.py`).
  Mide 24 × 29 mm y va sobre el relieve que dejó Meshy, en el pecho izquierdo.
- **Logos inventados:** el logo deportivo del pecho y el escudito del short quedan en azul (solo queda su relieve, muy leve).
- **Bordes finos:** la pintura del 3MF es por triángulo. En la espalda y el escudo la malla se subdividió hasta 0.3 mm de lado,
  así las letras no quedan dentadas.

El resto es igual que en la versión 2:
- 250 mm de alto.
- Hueco recto para el vaso de Ø100 × 160 mm, con 0.75 mm de juego por lado; el vaso asoma 8 mm.
- Las puntas del pelo de los costados van aparte, con pernos.

Archivos (carpeta `choppera_goku_boca_v4/`):
- `00_prueba_encastre.3mf`: imprimir primero.
- `07_espigas.3mf`: las 7 espigas (en cualquier color).
- `proyecto_todas_las_piezas.3mf`: proyecto de Bambu Studio, una placa por pieza.
- `01_choppera.3mf` … `06_pelo_der_2.3mf`: un 3MF por pieza.
- `reporte.json`: validación.
- `registro_armado.txt`: salida del script.
- Renders: `renders/v4_*.png` (los `v3_*` son de la versión anterior).

## Piezas

| # | Pieza | Colores | Medidas de impresión (mm) | Orientación | Soportes |
|---|---|---|---|---|---|
| 1 | choppera | azul, negro, piel, amarillo (AMS) | 236 × 169 × 250 | parada sobre la base | sí, árbol (brazos, mentón, pelo) |
| 2 | punta de pelo izq. 1 | negro | 29 × 35 × 32 | apoyada en la cara del corte | no |
| 3 | punta de pelo izq. 2 | negro | 14 × 19 × 16 | apoyada en la cara del corte | no |
| 4 | punta de pelo izq. 3 | negro | 5 × 9 × 4 | apoyada en la cara del corte | no (sin perno: solo pegamento) |
| 5 | punta de pelo der. 1 | negro | 27 × 33 × 32 | apoyada en la cara del corte | no |
| 6 | punta de pelo der. 2 | negro | 20 × 26 × 25 | apoyada en la cara del corte | no |
| 7 | espigas (7) | cualquiera | Ø5 × 13.4 (5) y Ø5 × 10.4 (2) | acostadas, sobre la cara plana | no |

Filamentos (AMS): 1 azul #284A82, 2 negro #0B0C0D, 3 piel #F7C1AE, 4 amarillo #E9B62A.

Sugerencias de impresión:
- Capa de 0.2 mm (para el texto de la espalda conviene 0.16 mm o menos).
- 3 perímetros, relleno del 10–15 %.
- Soportes árbol solo en voladizos de más de 50°. 3 a 4 perímetros, relleno 12–15 % gyroid.
- LA 12 mide 6 mm de alto, con trazos de unos 0.8 mm: se lee, pero es el detalle más chico.

## Armado

- Imprimí primero `00_prueba_encastre.3mf` y probá la espiga en los 5 agujeros.
- Las espigas cortas (10.4 mm) van en las puntas más finas, donde el agujero de la punta tiene 4 mm de profundidad.
- Probá en seco; después pegá con epoxi de 5 minutos o cianoacrilato en gel (espiga y cara del corte). Esperá 24 h antes de usar.
- La punta chiquita (pieza 4) no tiene perno: va solo con pegamento.

## Validación (`reporte.json`)

- Todas las piezas son estancas.
- Radio mínimo del hueco: 50.75 mm en toda la profundidad del vaso.
- Pared mínima alrededor del vaso: 3.5 mm. El 95 % de la pared tiene más de 6.9 mm.
- Todos los triángulos de la choppera tienen pintura.
- No se probó en Bambu Studio ni se imprimió.

## Regenerar

```
python3 -I scripts/choppera_meshy.py 20261212_015218_goku-boca-v2-meshy_abf9/multicolor3/model.3mf salida.3mf \
  --remap 1:2,2:3,3:1,4:2,5:4 --pintura scripts/pintura_boca_v2.py
```
Meshy separó la textura en 5 colores para no perder el amarillo; `--remap` los junta en los 4 del AMS (el gris pasa a negro).

Tareas de Meshy:
- Preview: 01a267f3-78b8-731c-8172-5ab097b4b851.
- Textura de Boca: 01a26887-2fcd-77d5-ae0e-581104d93501.
- Multicolor de 5 colores: 01a2688a-218a-7503-95c6-f124cb2e501f.

## Versiones anteriores

- `GUIA_ARMADO_v2_sin_escudo.md`: la misma figura con la camiseta lisa de Meshy, sin escudo ni texto.
- `GUIA_ARMADO_cortes_limpios.md`, `GUIA_ARMADO_hibrida.md`: versiones de la primera generación, descartadas.
