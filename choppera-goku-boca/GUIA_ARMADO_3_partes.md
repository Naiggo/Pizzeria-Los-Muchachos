# Choppera Goku x Boca: guía de impresión y armado (por piezas)

Archivo de proyecto: `choppera_goku_boca_partes.3mf` (Bambu Studio / OrcaSlicer, una pieza por placa).
Piezas sueltas: `choppera_goku_boca_partes/base.3mf`, `torso.3mf`, `cabeza.3mf`.
Vista previa: `renders/partes_resumen.png`.

Medidas con el vaso provisorio (boca Ø85, base Ø70, alto 140 mm): **altura total 245 mm**, escala ×3.27.

## Piezas

| # | Pieza | Medidas (mm) | Colores (AMS) | Cómo se imprime | Soportes |
|---|---|---|---|---|---|
| 1 | **Base** (zapatillas + piernas) | 120 × 80 × 47 | azul, amarillo, blanco | Parada sobre las suelas, con el bolsillo del encastre hacia arriba | No hacen falta (como mucho, en la punta de las zapatillas) |
| 2 | **Torso** (campera, brazos, manos, escudo, BO\|CA, XENEIZE 12; tiene el fondo del hueco) | 140 × 101 × 76 | azul, amarillo, piel | Parado, apoyado en el macho de abajo (la cara plana) | Árbol (tree) solo donde el laminador marque voladizos: puños y codos |
| 3 | **Cabeza** (cara + pelo + borde del cuello; arma la boca del vaso) | 223 × 122 × 130 | negro, piel, blanco, azul | Parada, apoyada en el anillo macho de abajo | Árbol (tree) bajo las puntas del pelo y bajo el mentón |

Todas las piezas entran derechas en la P2S (256 × 256 × 256), sin girarlas.

### Carga del AMS (4 ranuras)
- Cargá **azul, amarillo, blanco y piel**. Con eso imprimís la **base** y el **torso** sin tocar nada.
- Para la **cabeza**, cambiá el **amarillo por negro**: quedan azul, blanco, piel y negro.
- En la ventana de envío, asigná cada color del proyecto a la ranura donde lo cargaste.

## Encastres
- **Escalón de solape de 4 mm.** La pieza de abajo tiene una pollera exterior de 1.8 mm y un bolsillo de 4.2 mm de profundidad. La pieza de arriba tiene un macho que baja 4 mm.
- **Holgura:** 0.2 mm por lado (medida en el modelo: 0.198–0.199 mm).
- **Llaves antirrotación:** dos nervios, de **5 mm adelante** y **8 mm atrás**. Sumados al contorno irregular del cuerpo, cada pieza entra en una sola posición.
- **Costuras:**
  - base/torso: dentro del dobladillo amarillo de la campera;
  - torso/cabeza: en el cuello de la campera.
- **Pared en el encastre torso/cabeza:** mínimo 4.0 mm (1.8 de pollera + 2.0 de macho + holgura). Se engrosó a propósito en esa zona.

## Orden de armado
1. Sacá los soportes. Si un encastre queda duro, lijá suave el macho (lija 220). No lijes la pollera.
2. **Probá sin pegamento**: base → torso → cabeza, alineando los nervios (el ancho va atrás, en la espalda del "12").
3. Pegá la **base al torso**: pegamento en el bolsillo de la base, encastrá y apretá 1 minuto.
4. Pegá la **cabeza al torso** de la misma forma, con la cara alineada al frente del escudo.
5. Antes de usarla, esperá el curado completo: 24 h con epoxi.

### Pegamento recomendado
- **Epoxi bicomponente de 5 minutos.** Es el recomendado, porque la choppera va a estar fría y húmeda (condensación del vaso). Además llena cualquier luz chica del encastre.
- **Cianoacrilato en gel.** Sirve para un armado rápido, pero con la humedad y los golpes de temperatura se pone quebradizo. Si lo usás, ponelo solo en la pollera, poco y sin chorrear.

## Vaso de acero
- El vaso se apoya en el fondo del hueco, que está en el torso.
- La cabeza solo lo rodea y forma la boca, con un chaflán de 0.8 mm.
- La holgura es de 0.75 mm por lado.

## Regenerar con las medidas reales del vaso
```
cd choppera-goku-boca
scripts/regenerar.sh --boca 85 --base 70 --alto 140 --alto-max 245 --partes -o choppera_goku_boca_partes.3mf
```
Opciones útiles:
- `--cortes 14.5,36.5`: alturas de corte, en unidades del modelo de 0 a 75.
- `--encastre-alto 4`, `--encastre-holgura 0.2`, `--encastre-pollera 2.0`, `--pared-encastre 5`: medidas del encastre.
- **Sin `--alto-max`**: usa la escala ×4.07, sin deformar la figura. Queda de 306 mm, la cabeza mide 278 mm de ancho y hay que girarla ~134° para que entre; usa 2.2 veces más plástico.
