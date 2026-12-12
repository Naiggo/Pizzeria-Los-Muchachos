# Choppera Goku x Boca, cortes limpios (6 piezas)

Esta es la versión recomendada. Reemplaza a la híbrida (`GUIA_ARMADO_hibrida.md`), que tenía las juntas entre piezas
armadas con vóxeles: en el slicer se veían bordes desflecados y astillas.

**Qué cambió:** las piezas se separan con superficies lisas y simples, no siguiendo el contorno de cada color.
- **Cuello:** un plano horizontal (z 120.2), justo en el borde de arriba del cuello de la campera. Abajo, el cuerpo; arriba, la cabeza.
- **Cara / pelo:** la línea del pelo (con las puntas del flequillo) llevada en línea recta hacia el eje del vaso.
  Las paredes de la junta son radiales y lisas; el pelo baja desde arriba y calza sobre la cara.
- **Manos:** tapones radiales con la forma de la piel que se ve en cada bolsillo; entran desde afuera.
- **Suelas:** ya no son piezas aparte, van pintadas en el cuerpo (el cuerpo sigue en 4 colores).
- Juego de 0.12 mm por lado en cada junta (0.2 mm en total, medido punto por punto).
- 4 pernos Ø3.5 mm entre el cuerpo y la cabeza.

Archivos:
- **Proyecto Bambu Studio / OrcaSlicer:** `choppera_goku_boca_cortes_limpios.3mf` (una placa por pieza, con filamento base y pintura por cara).
- **Un 3MF por pieza:** carpeta `choppera_goku_boca_cortes_limpios/`, numerados como en la tabla; `reporte.json` con la validación.
- **Renders:** `renders/limpios_*.png` (armado frente / espalda / tres cuartos, explotados, primeros planos de cara, pecho, espalda y escudo).
- Script: `scripts/cortes_limpios.py`.

Medidas: 245 mm de alto, para **el vaso de acero real: Ø100 mm recto, 160 mm de alto**.
- Hueco Ø101.5 mm (0.75 mm de juego por lado), 152 mm de profundidad: el vaso asoma 8 mm.
- Pared mínima 3.2 mm; el cuerpo se infla solo donde falta pared (`--inflado angular`), de frente conserva la silueta original.

## Piezas

| # | Pieza | Colores | Medidas (mm) | Orientación | Soportes | Se arma |
|---|---|---|---|---|---|---|
| 1 | cuerpo (hueco del vaso, asiento del escudo, 4 pernos) | azul + amarillo + blanco + azul claro | 121 × 145 × 124 | parado sobre las suelas | sí (árbol): brazos y bolsillos | es la base |
| 2 | cara (con el frente del cuello) | piel + blanco + negro + azul | 78 × 142 × 78 | parada, como va | mínimos (árbol) | apoyada en el cuello |
| 3 | pelo (toda la cabeza menos la cara) | negro + azul + piel | 149 × 223 × 125 | parado, como va | sí (árbol): mechones | desde arriba |
| 4 | mano derecha (tapón) | piel | 15 × 8 × 16 | plana | no | desde afuera, en su bolsillo |
| 5 | mano izquierda (tapón) | piel | 17 × 8 × 18 | plana | no | desde afuera, en su bolsillo |
| 6 | escudo (parche) | marino + amarillo (relieve 0.6 mm) | 29 × 34 × 2.2 | plano, cara arriba | no | se pega en el asiento del pecho |

- Cada placa usa como máximo 4 filamentos: entra en un AMS.
- Todas entran en la cama de la P2S (256 mm).
- Capa de 0.2 mm; 0.12 mm en la placa 1 si querés las letras de la espalda más nítidas.

## Orden de armado

1. **Cuerpo (1).**
2. **Manos (4 y 5):** cada tapón entra en su bolsillo desde afuera (solo entra en una posición). Gota de CA.
3. **Cara (2):** se apoya sobre el plano del cuello, con los 2 pernos de adelante.
4. **Pelo (3):** desde arriba, sobre la cara y los 2 pernos de atrás.
5. **Escudo (6):** en el asiento del pecho izquierdo, franja CABJ horizontal. Gota de CA en el fondo.

Probá todo en seco antes de pegar (epoxi de 5 min o CA en gel). Esperá 24 h de curado. El vaso va suelto. No apta para lavavajillas.

## Validación (`reporte.json`)

- Las 6 piezas son estancas, sin interferencias entre ellas.
- Juego mínimo medido: cuerpo/escudo 0.10 mm; cuerpo/cara 0.20; cuerpo/pelo 0.20; cara/pelo 0.20.
- Radio mínimo en la altura del vaso: 50.75 mm en todas las piezas (= radio de diseño del hueco).
- Volumen de las piezas 1026.9 cm³ contra 1027.6 cm³ de la figura (la diferencia es el juego de las juntas).
- Los bordes de color dentro de cada pieza (pupilas, cejas, letras) siguen siendo pintura por triángulo, como en la versión anterior:
  de cerca se ven escalonados, a escala real son décimas de milímetro.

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

**Escudo:** es una pieza aparte, el parche `06_escudo.3mf`.
- Vector limpio desde el PNG (`escudo.py`, potrace):
  - Silueta, borde y línea interna con curvas suaves y simetría exacta (mitad derecha espejada).
  - Franja de bordes rectos.
  - Letras CABJ con esquinas vivas y chaflanes como el original, cada letra por separado, sin uniones entre letras (al menos 0.5 mm de amarillo entre ellas).
- Mide **29 × 34 mm** y va en el pecho izquierdo, centrado en x 36, z 98, tapando el escudo esculpido del modelo.
- **Por capas:** base marino de 1.6 mm y relieve amarillo de 0.6 mm (borde, línea interna y franja), con CABJ calado (se ve el marino).
- **Detalle mínimo de 0.5 mm:**
  - La línea amarilla interna mide 0.3 mm en la referencia: se dibuja de 0.5 mm parejo hacia adentro.
  - Los ojos de la A y la B, a 0.5 mm como mínimo.
- **Fidelidad:** ver `renders/escudo_vector_vs_png.png` y `renders/limpios_escudo_cenital.png`.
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

## Regenerar

```
# malla densa pintada (dump_camiseta.pkl) y parche del escudo (parche.pkl): ver GUIA_ARMADO_hibrida.md, pasos 1 y 2
python3 -I scripts/cortes_limpios.py dump_camiseta.pkl parche.pkl choppera_goku_boca_cortes_limpios.3mf   # ≈1 min
RENDER_PROD=1 python3 -I scripts/render_color.py choppera_goku_boca_cortes_limpios/armado.pkl renders/limpios
```
Variables: `CL_JUEGO` (juego por lado, 0.12), `CL_CUELLO` (altura del plano del cuello), `CL_DEBUG=mapa.png` (mapa de la cara y el pelo).

## Otras versiones

- `choppera_goku_boca_hibrida.3mf`: 8 piezas con juntas por vóxeles (guía en `GUIA_ARMADO_hibrida.md`). Reemplazada por esta.
- `choppera_goku_boca_por_color.3mf`, `choppera_goku_boca_partes.3mf`, `choppera_goku_boca_vaso-provisorio.3mf`: versiones anteriores.
