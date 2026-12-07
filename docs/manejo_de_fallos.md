# Qué hace el flujo cuando algo falla

Principio general: **es mejor mostrar datos completos de hace 15 minutos que datos nuevos a medias**.
Por eso cada paso corre en una transacción y su punto de control (checkpoint) se guarda en la
misma transacción: o se guarda todo, o no se guarda nada y la siguiente corrida vuelve a intentar
desde el mismo punto.

| Qué falla | Qué hace el flujo | Por qué |
|-----------|-------------------|---------|
| Binance no responde o da error | Reintenta 3 veces esperando 2, 4 y 8 segundos. Si sigue fallando, el paso `bronze_velas` queda en FALLO y el flujo **sigue** con las otras fuentes. | Las órdenes y los clientes no dependen de que Binance responda. La siguiente corrida pide desde la última vela guardada, así que el hueco se rellena solo (hasta 1,000 horas por consulta). |
| Binance responde 429 o 418 (límite de uso) | Espera los segundos que indica el encabezado `Retry-After` antes de reintentar. | Lo pide la documentación de Binance: seguir pidiendo después de un 429 lleva a que bloqueen la IP. |
| Falla un símbolo a la mitad de la descarga | Cada símbolo es su propia transacción: los que terminaron se quedan y el que falló se repite completo en la siguiente corrida. | No se pierde lo que ya se descargó y no se duplica nada (llave única `symbol, open_time_ms`). |
| El generador está escribiendo un archivo cuando corre la ingesta | No pasa: el generador escribe `orders_x.tmp` y lo renombra a `.jsonl` al terminar; la ingesta solo lee `.jsonl`. | Renombrar es atómico; nunca se lee un archivo a medias. |
| Falla la carga de un archivo de órdenes | Ese archivo no se registra en `ops.archivos_cargados` y se vuelve a cargar completo en la siguiente corrida. | Las líneas usan la llave única `(archivo, linea)`, así que recargar no duplica. |
| Llega una fila mala (JSON roto, cliente inexistente, cantidad 0, duplicado, etc.) | No detiene nada: la fila va a `silver.rechazos` con su motivo y se cuenta como rechazada en el registro. | Una fila mala no debe frenar las miles de filas buenas, pero no puede llegar a gold. |
| Falla un SQL de silver o gold | Se revierte **todo** silver y gold de esa corrida (una sola transacción), el paso queda en FALLO, los demás en REVERTIDO y no corre el modelo. | Gold nunca queda a medias (por ejemplo, órdenes nuevas sin su exposición). Los checkpoints de silver también se revierten, así que la siguiente corrida reprocesa lo mismo. |
| Una prueba de calidad con severidad `error` encuentra filas malas | Igual que el caso anterior: se revierte la corrida completa. | Si algo se coló a pesar de la validación, se prefiere no publicar. |
| Una prueba con severidad `aviso` encuentra filas | Se registra como AVISO con ejemplos y el flujo sigue. | Son situaciones conocidas que no se pueden corregir en el flujo: horas que Binance no publicó, o una posición negativa de unos minutos por una orden tardía. |
| Falla el modelo | El paso queda en FALLO; el dashboard sigue mostrando el último pronóstico con su hora de emisión. | El pronóstico anterior sigue siendo útil y el resto del flujo no depende del modelo. |
| Se lanza una corrida manual mientras corre la programada | La segunda corrida no hace nada y lo avisa (candado `pg_try_advisory_lock`). APScheduler además usa `max_instances=1` y `coalesce=True`. | Dos corridas al mismo tiempo podrían procesar el mismo rango dos veces. |
| Se cae Postgres | El paso falla y se registra; Docker reinicia los servicios (`restart: unless-stopped`) y la siguiente corrida retoma desde los checkpoints. El dashboard muestra un aviso en lugar de datos. | Todo el estado está en Postgres; los archivos de `landing/` siguen ahí para recargarse. |
| Una orden llega tarde (event_time de hace varios minutos) | Se acepta y se asigna a la hora de su `event_time`. La exposición se recalcula desde esa hora. | La foto de cada hora debe incluir todas las órdenes que ocurrieron en ella, aunque lleguen después. |

## Qué pasa si se corre dos veces

| Paso | Segunda corrida seguida |
|------|-------------------------|
| bronze_velas | Pide desde la última vela guardada; la vela en curso se ignora. 0 filas nuevas. |
| bronze_clientes / posiciones | Mismo sha256 que el checkpoint: no lee nada. |
| bronze_ordenes | No hay archivos fuera de `ops.archivos_cargados`: no lee nada. |
| silver.* | Solo procesa ids de bronze mayores al checkpoint: 0 filas. |
| gold.dim_* | `ON CONFLICT DO NOTHING` y SCD 2 por hash: si nada cambió, no se toca ninguna fila. |
| gold.fact_velas_hora / fact_ordenes | Solo inserta lo que no existe. |
| gold.fact_exposicion_hora | Recalcula desde la hora más vieja pendiente; si no hay pendientes, el rango queda vacío. |
| modelo_volatilidad | Si no hay una hora nueva desde el último pronóstico, no hace nada. |

Comprobación: `python -m cryptorisk.run huella` antes y después da exactamente lo mismo.

## Registro de cada corrida

Cada paso escribe una fila en `ops.corridas` y una línea JSON en `logs/pipeline.log` con: `run_id`,
tipo (manual o programada), paso, inicio y fin en UTC, duración, estado (OK, AVISO, FALLO,
REVERTIDO), filas leídas, escritas y rechazadas, detalle (por ejemplo, rechazos por motivo,
archivos cargados o la huella de gold) y el error si lo hubo.
