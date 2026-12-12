# Choppera Goku x Boca, versión 2 (Meshy, una sola pieza)

Hecha de cero con Meshy: el modelo, la textura y la separación en 4 colores son de Meshy, sin retoques de forma.
Sobre ese modelo solo se hizo esto (`scripts/choppera_meshy.py`):
1. **Escala:** 250 mm de alto. En planta se ensanchó un 28 % para que entre el vaso con pared de 3.2 mm o más.
2. **Hueco del vaso:** cilindro recto de Ø101.5 mm (0.75 mm de juego por lado) y 152 mm de profundidad: el vaso asoma 8 mm.
   El hueco que Meshy dejó en la cabeza era más ancho que el vaso y estaba corrido; se rellenó primero, así el hueco queda parejo.
3. **Puntas del pelo a los costados:** con ellas la figura mide 300 mm de ancho y no entra en la cama de la P2S (256 mm).
   Se cortaron con dos planos verticales a 236 mm de ancho; se imprimen aparte en negro y se pegan con pernos.
4. **Pintura:** cada triángulo que no tocó ningún corte conserva exactamente la pintura de Meshy (1 687 349 de 1 742 446).
   El interior del hueco y la boca van en amarillo; las caras de los cortes, en negro.

Archivos (carpeta `choppera_goku_boca_v2_meshy/`):
- `proyecto_todas_las_piezas.3mf`: proyecto de Bambu Studio, una placa por pieza.
- `01_choppera.3mf` … `06_pelo_der_2.3mf`: un 3MF por pieza.
- `reporte.json`: validación.
- Renders: `renders/v2_*.png`.

## Piezas

| # | Pieza | Colores | Medidas de impresión (mm) | Orientación | Soportes |
|---|---|---|---|---|---|
| 1 | choppera | azul, negro, piel, amarillo (AMS) | 246 × 169 × 250 | parada sobre la base | sí, árbol (brazos, mentón, pelo) |
| 2 | punta de pelo izq. 1 | negro | 29 × 35 × 32 | apoyada en la cara del corte | no |
| 3 | punta de pelo izq. 2 | negro | 14 × 19 × 16 | apoyada en la cara del corte | no |
| 4 | punta de pelo izq. 3 | negro | 5 × 9 × 4 | apoyada en la cara del corte | no (sin perno: solo pegamento) |
| 5 | punta de pelo der. 1 | negro | 27 × 33 × 32 | apoyada en la cara del corte | no |
| 6 | punta de pelo der. 2 | negro | 20 × 26 × 25 | apoyada en la cara del corte | no |

Filamentos (AMS): 1 azul #284A82, 2 negro #0B0C0D, 3 piel #F7C1AE, 4 amarillo #E9B62A.

Sugerencias de impresión:
- Capa de 0.2 mm, 3 perímetros, relleno del 10–15 % (la pieza es maciza: 2.46 L de volumen).
- La choppera mide 246 mm de ancho: centrada entra en la cama de 256 mm, pero queda poco margen para la torre de purga.
  Ubicá la torre en una esquina libre (adelante o atrás, que la figura mide 169 mm de fondo).

## Armado

- 4 pernos Ø3 mm × 5 mm salen del costado de la cabeza; cada punta tiene su agujero (0.15 mm de holgura).
- Probá en seco, después una gota de cianoacrilato en gel en la cara del corte.
- La punta chiquita (pieza 4) no tiene perno: va con pegamento solo.

## Validación (`reporte.json`)

- Todas las piezas son estancas.
- Radio mínimo del hueco: 50.75 mm, el de diseño, en toda la profundidad del vaso.
- Pared mínima alrededor del vaso: 3.5 mm (el 95 % tiene más de 6.9 mm).
- No se probó en Bambu Studio ni se imprimió. El 3MF usa el mismo esquema que el que entrega Meshy.

## Lo que viene de Meshy y no se tocó

- El escudo del pecho es el que dibujó Meshy: no es el de Boca. Se puede reemplazar por el parche vectorial (`scripts/escudo.py`).
- La espalda no tiene GOKU / 9 / LA 12.
- Los ojos quedan en piel y negro (con 4 colores Meshy no separa el blanco).

## Regenerar

```
python3 -I scripts/choppera_meshy.py 20261212_015218_goku-boca-v2-meshy_abf9/multicolor/model.3mf salida.3mf --alto 250 --vaso-diam 100 --vaso-alto 160
```
Tareas de Meshy: preview 01a267f3-78b8-731c-8172-5ab097b4b851, textura 01a267f5-c645-724a-b768-74f60630013d,
multicolor 01a267f7-961a-77ee-aa04-a3a5dcfe48ef. Créditos de esta versión: 80 en previews (4) + 10 textura + 10 multicolor.

## Versiones anteriores

`GUIA_ARMADO_cortes_limpios.md`, `GUIA_ARMADO_hibrida.md` y las demás: Goku de la primera generación de Meshy, deformado y cortado a mano. Reemplazadas por esta.
