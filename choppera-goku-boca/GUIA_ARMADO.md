# Choppera Goku x Boca, versión híbrida (7 piezas)

Esta es la versión recomendada:
- **7 piezas** que encastran con pernos.
- Los detalles (escudo CABJ, BO|CA, XENEIZE, 12, cierre, rayas y dobladillo, y los ojos) van **pintados por cara** y se imprimen con el AMS.
- No lleva incrustaciones ni rebajes.

Archivos:
- **Proyecto Bambu Studio / OrcaSlicer:** `choppera_goku_boca_hibrida.3mf`.
  - Una placa por pieza.
  - Cada pieza ya trae su filamento base y la pintura por cara.
- **Un 3MF por pieza:** carpeta `choppera_goku_boca_hibrida/`, numerados como en la tabla.
  - En la misma carpeta, `reporte.json` tiene los datos de validación.
- **Renders:** `renders/hibrida_armado_frente.png`, `renders/hibrida_armado_espalda.png`, `renders/hibrida_armado_tres_cuartos.png` y `renders/hibrida_explotado_frente.png`.
  - Explotadas: `renders/hibrida_explotado_espalda.png`, `renders/hibrida_estructurales_explotado.png` y `renders/hibrida_estructurales_explotado_atras.png`.
  - Primeros planos: `renders/hibrida_primer_plano_cara.png`, `renders/hibrida_primer_plano_pecho.png`, `renders/hibrida_primer_plano_espalda.png` y `renders/hibrida_primer_plano_punta_pelo.png` (mechón trasero sobre el borde).
  - Comparación lado a lado con el modelo texturizado de Meshy: `renders/hibrida_comparacion_meshy.png`.
- **Superficie:** el exterior de cada pieza es la superficie lisa original del modelo (malla densa de 1.7 M caras, la misma de `choppera_goku_boca_vaso-provisorio.3mf`).
  - Los cortes entre piezas solo definen las juntas internas.
  - La pintura sale cara por cara de esa misma malla.
- **Análisis de Meshy:** informes en `choppera_goku_boca_hibrida/meshy/`.

### Mechón trasero sobre el borde

El mechón de atrás a la izquierda sobresale por encima del borde de la boca.
- Antes, el chaflán del borde lo cortaba en recto y dejaba una muesca.
- Ahora se dobla hacia afuera lo justo para librar el borde, con 2 mm de margen (`build_choppera.py --doblar-pelo 2`).
  - El corrimiento crece con la altura: la punta se curva, no se aplasta.
  - Después se alisa con un filtro Taubin, que no encoge la malla. Ver `hibrida.py`, `HIB_SUAVIZAR_PUNTAS`.
- La grilla de cortes se amplía 8 mm (`HIB_PAD`), para que no recorte la punta doblada en plano.
- Por encima del borde no queda ningún corte recto.

Medidas: 245 mm de alto, para el vaso provisorio (boca Ø85, base Ø70, alto 140 mm).

## Filamentos (AMS)

| Ranura | Color |
|---|---|
| 1 | blanco |
| 2 | piel |
| 3 | azul |
| 4 | amarillo |
| 5 | negro |

Son 5 filamentos, pero ninguna placa usa más de 3.

## Piezas

| # | Pieza | Colores | Medidas impresas (mm) | Orientación | Soportes | Entra |
|---|---|---|---|---|---|---|
| 1 | cuerpo (con el hueco del vaso) | azul + amarillo (pintado) | 102 × 140 × 133 | parado, boca arriba | sí (árbol): brazos y bolsillos | es la base |
| 2 | mano derecha | piel | 30 × 22 × 34 | dada vuelta (−Z) | sí (árbol), pocos | desde adelante |
| 3 | cara | piel + blanco + negro (ojos y cejas) | 82 × 123 × 98 | dada vuelta (−Z) | mínimos | desde arriba |
| 4 | pelo | negro | 126 × 223 × 131 | parado | sí (árbol): mechones | desde arriba |
| 5 | mano izquierda | piel | 27 × 20 × 27 | dada vuelta (−Z) | mínimos | desde adelante |
| 6 | suela derecha | amarillo | 52 × 15 × 66 | de canto (+Y) | mínimos | desde abajo |
| 7 | suela izquierda | amarillo | 52 × 15 × 65 | de canto (+Y) | mínimos | desde abajo |

- La orientación de cada 3MF ya es la de impresión.
- Todas las piezas entran en la cama de la P2S (256 mm).
- Las placas 1 y 3 son multicolor: necesitan el AMS y torre de purga.
- Las otras placas son de un solo filamento.
- Capa de 0.2 mm. Si querés el escudo y las letras más nítidos, usá 0.12 mm en la placa 1.

## Orden de armado

1. **Cuerpo (1):** es la base.
2. **Suelas (6 y 7):** de abajo hacia arriba, 2 pernos cada una.
3. **Manos (2 y 5):** desde adelante, 2 pernos cada una.
4. **Cara (3):** desde arriba, apoyada en el cuello, 2 pernos.
5. **Pelo (4):** desde arriba, sobre la cara y el cuerpo, 2 pernos a cada una.

Detalles del armado:
- Probá todo en seco.
- Las uniones se pegan con epoxi de 5 min o con cianoacrilato en gel.
- Los pernos solo guían la pieza: cada una entra en una sola posición.
- Antes de usar la choppera, esperá 24 h de curado.
- El vaso de acero va suelto en el hueco.
- No es apta para lavavajillas.

## Encastres

- **Pernos:** 14 en total.
  - Ø3.5 mm y 4 mm de largo, impresos con la pieza.
  - Agujeros con **0.2 mm de holgura radial**, al menos 1.6 mm de pared alrededor.
- **Juntas entre piezas:** 0.17 mm de juego de diseño (`HIB_JUEGO`).
  - Medido, el juego queda en **0.116 mm como mínimo** en todos los pares (`min_gap` de manifold3d, punto por punto).
  - Ningún punto de ninguna junta queda por debajo de 0.1 mm.
  - El suavizado del corte no es exacto, por eso el diseño lleva 0.17 para asegurar al menos 0.1.
  - La pieza que se arma después cede ese espacio.
  - El pelo y la cara quedan al ras por afuera.
  - Toda la holgura de cada perno, raíz incluida, está despejada en las otras piezas.

## Validación

- Las 7 piezas son estancas.
- No hay interpenetración entre piezas.
- **Exterior:** las caras paralelas a la superficie original están sobre ella, a menos de 0.01 mm.
  - Cuerpo: 53 144 mm².
  - Pelo: 60 614 mm².
  - Cara: 16 237 mm².
  - Las manos y las suelas se desvían 0.036 mm como máximo.
- **Caras a 0.01–1 mm de la superficie original:** cuerpo 215 mm², cara 683 mm², pelo 2155 mm².
  - Cerca del 98 % está en el hueco del vaso: donde la junta corre casi paralela a la pared, cuerpo 204, cara 670 y pelo 2121 mm². No se ve.
  - En el exterior visible quedan cuerpo 10, cara 14 y pelo 34 mm².
    - Son fragmentos menores de 20 mm² sobre las líneas de junta.
    - Están a menos de 1 mm, que es el filo del juego.
- Volumen de las piezas: 1320 cm³. Volumen de la figura: 1324 cm³.
- En los renders se leen nítidos CABJ, BOCA, XENEIZE y 12.
- **Triángulos degenerados:** los cortes dejan astillas de área casi cero.
  - Se eliminan sin abrir la malla: `scripts/limpiar_degeneradas.py` (simplify de 0.001 mm, flips y colapsos con condición de enlace).
- **Formato Bambu Studio 2.x:** el mismo esquema que el 3MF de Meshy, que abre en Bambu.
  - `3D/Objects/*.model` con `paint_color` 4/8/0C/1C/2C.
  - `Metadata/model_settings.config` con extrusor por objeto y por parte.
  - `filament_colour` con 5 colores en `project_settings.config`.
  - Los 8 archivos pasan un decodificador independiente sin problemas.
- **Meshy `analyze-printability`** (gratis, 0 créditos), corrido sobre cada pieza tal como se exporta:

| Pieza | Resultado | Errores | Estanca | Aristas no-manifold | Agujeros | Degenerados |
|---|---|---|---|---|---|---|
| 01 cuerpo | healthy | 0 | sí | 0 | 0 | 0 |
| 02 mano derecha | healthy | 0 | sí | 0 | 0 | 0 |
| 03 cara | warning | 0 | sí | 0 | 0 | 1 |
| 04 pelo | warning | 0 | sí | 0 | 0 | 2 |
| 05 mano izquierda | healthy | 0 | sí | 0 | 0 | 0 |
| 06 suela derecha | healthy | 0 | sí | 0 | 0 | 0 |
| 07 suela izquierda | healthy | 0 | sí | 0 | 0 | 0 |

Los 3 warnings son triángulos de área casi cero. El slicer los ignora y no afectan la impresión.

## Regenerar

```
CHOPPERA_DUMP=dump.pkl PC_STAGE=etapa.pkl scripts/regenerar.sh --alto-max 245 --por-color --suavizado 1.0 -o /tmp/por_color.3mf   # solo para la etapa (≈13 min)
HIB_JUEGO=0.17 python3 scripts/hibrida.py dump_denso.pkl etapa.pkl choppera_goku_boca_hibrida.3mf    # ≈7 min (dump de la malla densa con el pelo doblado: regenerar.sh --caras 0 --doblar-pelo 2 con CHOPPERA_DUMP)
RENDER_PROD=1 python3 -I scripts/render_color.py choppera_goku_boca_hibrida/armado.pkl renders/hibrida
```

## Otras versiones

- `choppera_goku_boca_por_color.3mf`: 35 piezas de un solo color con incrustaciones (guía en `GUIA_ARMADO_por_color.md`). No se recomienda: las incrustaciones salen desflecadas.
- `choppera_goku_boca_partes.3mf`: 3 piezas multicolor (guía en `GUIA_ARMADO_3_partes.md`).
- `choppera_goku_boca_vaso-provisorio.3mf`: una sola pieza multicolor.
