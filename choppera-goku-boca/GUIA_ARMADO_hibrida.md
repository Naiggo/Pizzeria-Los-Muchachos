# Choppera Goku x Boca, versión híbrida (8 piezas)

Esta es la versión recomendada:
- **7 piezas** que encastran con pernos, más el **escudo** como parche aparte.
- Los detalles (franja con filetes, XENEIZE, GOKU, 9, LA 12, cierre, rayas, dobladillo y ojos) van **pintados por cara** y se imprimen con el AMS.
- El escudo CABJ es un parche vectorial en relieve.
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
  - Espalda contra la camiseta real: `renders/hibrida_comparacion_camiseta.png`.
  - Escudo: `renders/hibrida_primer_plano_escudo.png`, `renders/hibrida_escudo_cenital.png` y `renders/escudo_vector_vs_png.png`.
- **Superficie:** el exterior de cada pieza es la superficie lisa original del modelo (malla densa de 1.7 M caras, la misma de `choppera_goku_boca_vaso-provisorio.3mf`).
  - Los cortes entre piezas solo definen las juntas internas.
  - La pintura sale cara por cara de esa misma malla.
- **Análisis de Meshy:** los informes anteriores eran de la versión para el vaso provisorio y se sacaron; la validación propia (piezas cerradas, sin choques, juegos) está en `reporte.json`.

### Mechón trasero sobre el borde

El mechón de atrás a la izquierda sobresale por encima del borde de la boca.
- Antes, el chaflán del borde lo cortaba en recto y dejaba una muesca.
- Ahora se dobla hacia afuera lo justo para librar el borde, con 2 mm de margen (`build_choppera.py --doblar-pelo 2`).
  - El corrimiento crece con la altura: la punta se curva, no se aplasta.
  - Después se alisa con un filtro Taubin, que no encoge la malla. Ver `hibrida.py`, `HIB_SUAVIZAR_PUNTAS`.
- La grilla de cortes se amplía 8 mm (`HIB_PAD`), para que no recorte la punta doblada en plano.
- Por encima del borde no queda ningún corte recto.

Medidas: 245 mm de alto, para **el vaso de acero real: Ø100 mm recto, 160 mm de alto**.
- Hueco: Ø101.5 mm parejo (0.75 mm de juego por lado), 152 mm de profundidad: el vaso asoma 8 mm.
- La pared queda de 3.2 mm como mínimo (`--pared-color 3.2`). Donde el modelo original era más fino, el cuerpo se infla **solo en la dirección en que falta pared** (`--inflado angular`): sobre todo atrás y algo adelante. De frente conserva la silueta del Goku original (ver `renders/comparacion_gordura.png`: original, inflado parejo e inflado angular).
- El asiento del escudo se recorta contra el hueco, para que no toque el vaso.
- Regenerar: `--boca 100 --base 100 --alto 160 --alto-max 245 --inflado angular --pared-color 3.2`, y en `camiseta.py` `CAMISETA_X_TORSO=52 ESCUDO_X=36 ESCUDO_Z=98 ESCUDO_ALTO=34`.

## Estética de camiseta de Boca

Referencias: `referencias/escudo_cabj_clasico.png` y `referencias/camiseta_espalda.webp`. Se generan con `scripts/camiseta.py` y `scripts/escudo.py`.

**Torso:**
- Franja horizontal amarilla de 13 mm (z 68–81) con filetes azul claro de 2 mm arriba y abajo.
- Cruza adelante y atrás. Los brazos conservan sus rayas.
- El "BO|CA" de la panza se sacó; queda el dobladillo amarillo.
- El cierre delantero no se tocó.

**Espalda:**
- "XENEIZE" chico en amarillo, en el cuello (4 mm).
- "GOKU" en blanco (8 mm de alto, 22.6 mm de ancho).
- "9" en blanco (24.2 mm de alto), cruzando la franja como el número de la camiseta.
- "LA 12" en blanco debajo del número (6 mm).

**Tipografía:**
- Nombre, XENEIZE y LA 12: **Teko SemiBold** (OFL, `scripts/fuentes/`).
- De 12 fuentes condensadas libres, es la más parecida al nombre de la camiseta: IoU 0.78 contra el "PAREDES" de la foto, la misma proporción y terminaciones rectas.
- Ninguna fuente reproduce el "5" de la camiseta: tiene trazo recto y una bajada diagonal con pie, y todas las fuentes tienen la panza redonda.
- Por eso **el "9" está dibujado a mano** con la geometría de ese "5": barra superior, ojo rectangular y la misma bajada diagonal con pie.
- Lámina: `renders/tipografia_comparacion.png`.

**Escudo:** es una pieza aparte, el parche `08_escudo.3mf`.
- Vector limpio desde el PNG (`escudo.py`, potrace):
  - Silueta, borde y línea interna con curvas suaves y simetría exacta (mitad derecha espejada).
  - Franja de bordes rectos.
  - Letras CABJ con esquinas vivas y chaflanes como el original, cada letra por separado, sin uniones entre letras (al menos 0.5 mm de amarillo entre ellas).
- Mide **29 × 34 mm** y va en el pecho izquierdo, centrado en x 36, z 98, tapando el escudo esculpido del modelo.
- **Por capas:** base marino de 1.6 mm y relieve amarillo de 0.6 mm (borde, línea interna y franja), con CABJ calado (se ve el marino).
- **Detalle mínimo de 0.5 mm:**
  - La línea amarilla interna mide 0.3 mm en la referencia: se dibuja de 0.5 mm parejo hacia adentro.
  - Los ojos de la A y la B, a 0.5 mm como mínimo.
- **Fidelidad:** ver `renders/escudo_vector_vs_png.png` y `renders/hibrida_escudo_cenital.png`.
- **Montaje:** el pecho es un barril y cae 11 mm en el ancho del escudo, así que un parche plano no apoya.
  - El cuerpo lleva un **asiento plano** con un labio de 1 mm alrededor, y un rebaje con 0.15 mm de juego lateral y 0.1 mm de fondo.
  - El parche queda 1 mm encastrado en su marco y sobresale ~1 mm del pecho en el centro.
  - Se pega con una gota de CA o epoxi.
- **Impresión del parche:** plano, con la cara del escudo arriba, sin soportes.
  - El 3MF ya trae pintado el amarillo del relieve, así que el AMS lo hace solo.
  - **Alternativa sin AMS:** imprimir en marino y poner un **cambio de filamento a 1.6 mm de altura** a amarillo. En Bambu Studio: clic derecho en la barra de capas → "Add color change" en la capa que empieza en 1.6 mm. Con capa de 0.2 mm es la capa 9; con 0.12 mm, la capa 14.

## Filamentos (AMS)

Colores muestreados de las referencias. Son los de `filament_colour` en los 3MF y los de los renders.

| Ranura | Color | Hex | Sugerencia de filamento real (a confirmar) |
|---|---|---|---|
| 1 | blanco (nombre, número, ojos) | #FFFFFF | Bambu PLA Basic Jade White |
| 2 | piel | #F7C1AE | Bambu PLA Basic Beige / PLA Matte Latte Brown |
| 3 | azul camiseta | #284A82 | Bambu PLA Basic Blue (#0A2989) / PLA Matte Dark Blue |
| 4 | amarillo (franja, dobladillo, XENEIZE, relieve del escudo) | #E9B62A | Bambu PLA Basic Sunflower Yellow / PLA Matte Lemon Yellow |
| 5 | negro | #0B0C0D | Bambu PLA Basic Black |
| 6 | azul claro (filetes) | #3556A8 | Bambu PLA Basic Cobalt Blue / PLA Matte Ice Blue (más claro) |
| 7 | marino (base del escudo) | #182A4E | Bambu PLA Matte Marine Blue / PLA Basic Navy Blue |

- Las sugerencias son solo eso: hay que confirmarlas con el usuario y con la muestra física.
- El amarillo del escudo (#F9BB31) y el de la camiseta (#E9B62A) son muy parecidos. Se usa un solo amarillo.
- **Cada placa usa como máximo 4 filamentos**, así que entra en un AMS:
  - El cuerpo usa azul + amarillo + blanco + azul claro.
  - La cara usa piel + blanco + negro.
  - El escudo usa marino + amarillo.
  - El resto, uno solo.

## Piezas

| # | Pieza | Colores | Medidas impresas (mm) | Orientación | Soportes | Entra |
|---|---|---|---|---|---|---|
| 1 | cuerpo (con el hueco del vaso y el asiento del escudo) | azul + amarillo + blanco + azul claro (pintado) | 121 × 129 × 145 | acostado (+X) | sí (árbol): brazos y bolsillos | es la base |
| 2 | cara | piel + blanco + negro (ojos y cejas) | 77 × 142 × 82 | dada vuelta (−Z) | mínimos | desde arriba |
| 3 | pelo | negro | 149 × 223 × 125 | parado | sí (árbol): mechones | desde arriba |
| 4 | mano izquierda | piel | 25 × 29 × 40 | de costado (−X) | sí (árbol), pocos | desde adelante |
| 5 | mano derecha | piel | 41 × 35 × 26 | de canto (+Y) | sí (árbol), pocos | desde adelante |
| 6 | suela derecha | amarillo | 52 × 15 × 66 | de canto (+Y) | mínimos | desde abajo |
| 7 | suela izquierda | amarillo | 52 × 15 × 65 | de canto (+Y) | mínimos | desde abajo |
| 8 | escudo (parche) | marino + amarillo (relieve de 0.6 mm) | 29 × 34 × 2.2 | plano, cara arriba | no | se pega en su asiento del pecho |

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
6. **Escudo (8):** al asiento del pecho izquierdo, con la franja CABJ horizontal. Una gota de CA en el fondo del rebaje.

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

- Las 8 piezas son estancas.
- Juego del escudo en su rebaje: 0.1 mm o más (0.15 mm de lado y 0.1 mm de fondo).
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
| 01 cuerpo (con asiento del escudo, reanalizado) | healthy | 0 | sí | 0 | 0 | 0 |
| 02 mano derecha | healthy | 0 | sí | 0 | 0 | 0 |
| 03 cara | warning | 0 | sí | 0 | 0 | 1 |
| 04 pelo | warning | 0 | sí | 0 | 0 | 2 |
| 05 mano izquierda | healthy | 0 | sí | 0 | 0 | 0 |
| 06 suela derecha | healthy | 0 | sí | 0 | 0 | 0 |
| 07 suela izquierda | healthy | 0 | sí | 0 | 0 | 0 |
| 08 escudo (nuevo) | healthy | 0 | sí | 0 | 0 | 0 |

Los 3 warnings son triángulos de área casi cero. El slicer los ignora y no afectan la impresión.

## Regenerar

```
CHOPPERA_DUMP=dump.pkl PC_STAGE=etapa.pkl scripts/regenerar.sh --alto-max 245 --por-color --suavizado 1.0 -o /tmp/por_color.3mf   # solo para la etapa (≈13 min)
python3 scripts/camiseta.py dump_denso.pkl dump_camiseta.pkl parche.pkl     # pintura de camiseta + escudo vectorial
HIB_PARCHE=parche.pkl python3 scripts/hibrida.py dump_camiseta.pkl etapa.pkl choppera_goku_boca_hibrida.3mf    # ≈7 min (dump de la malla densa con el pelo doblado: regenerar.sh --caras 0 --doblar-pelo 2 con CHOPPERA_DUMP)
RENDER_PROD=1 python3 -I scripts/render_color.py choppera_goku_boca_hibrida/armado.pkl renders/hibrida
```

## Otras versiones

- `choppera_goku_boca_por_color.3mf`: 35 piezas de un solo color con incrustaciones (guía en `GUIA_ARMADO_por_color.md`). No se recomienda: las incrustaciones salen desflecadas.
- `choppera_goku_boca_partes.3mf`: 3 piezas multicolor (guía en `GUIA_ARMADO_3_partes.md`).
- `choppera_goku_boca_vaso-provisorio.3mf`: una sola pieza multicolor.
