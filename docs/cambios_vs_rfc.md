# Cambios respecto al RFC

El RFC del 24 de noviembre guió la construcción. Estos son los cambios, en qué sección del RFC
ocurren y por qué.

| # | Sección del RFC | Qué decía el RFC | Qué se construyó | Por qué |
|---|-----------------|------------------|------------------|---------|
| 1 | 6 y 7c (capas) | Esquemas `raw`, `staging`, `dw` y `mart` | Esquemas `bronze`, `silver` y `gold` (las vistas por pregunta viven en `gold`) más `ops` | Los criterios de evaluación piden explícitamente bronze, silver y gold, cada uno en su esquema. La función de cada capa es la misma. |
| 2 | 6, 7a y 7d (cola de órdenes) | Kafka (KRaft) con productor y consumidor | El generador deja archivos JSONL en `landing/orders/` cada 5 minutos; la ingesta carga solo los archivos nuevos | Con ~88 mil órdenes al día un micro-batch cada 15 minutos alcanza (el propio RFC ya lo decía en Non-Goals). Kafka agregaba un contenedor pesado y más puntos de falla. Con archivos, el punto de control se ve y se demuestra fácil (`ops.archivos_cargados`), y escribir en `.tmp` y renombrar evita leer archivos a medias. Se pierde la retención de mensajes de Kafka, pero los archivos se quedan en disco y cumplen esa función. |
| 3 | 7e y 9 (reproducibilidad) | `requirements.txt` con versiones fijas | `pyproject.toml` + `uv.lock` con uv | Los criterios de evaluación piden uv. |
| 4 | 7b, P2 (comentario de Oscar Senday) | Columnas `larga_usd` y `corta_usd` | P2 muestra exposición, clientes y porcentaje del total. El simulador rechaza ventas sin saldo y limita la venta a lo que el cliente tiene; la prueba `exposicion_sin_cortos` lo vigila | Sin margen no se puede vender lo que no se tiene; las posiciones cortas contradecían el alcance (sección 4). |
| 5 | 7b, P4 y 9 (comentario de Oscar Senday) | P4 usa las 2 criptos con mayor volatilidad del modelo, sin decir qué pasa si el modelo es malo | Se comparan ingenua, EWMA, Ridge y HistGradientBoosting y se publica el de menor error. Si ninguno le gana a la ingenua, se publica la ingenua. El dashboard dice qué modelo se usó | Así P4 nunca depende de un modelo peor que la referencia y Laura sabe de dónde salen las 2 criptos. |
| 6 | 7d, etapa 8 (modelo) | Solo Ridge contra ingenua, re-entrenamiento semanal | Cuatro modelos con validación walk-forward; se re-entrena cada vez que hay una hora nueva | Entrenar los cuatro tarda unos 10 segundos, así que no hacía falta esperar a la semana. Más modelos permiten justificar mejor la elección. |
| 7 | 7c (`fact_ordenes`) | `es_tardio` cuando `kafka_ts - event_time > 60 s` | `es_tardio` cuando `emitido_en - event_time > 60 s` (el generador agrega `emitido_en` a cada orden) | Sin Kafka no existe `kafka_ts`; `emitido_en` cumple el mismo papel. |
| 8 | 7f (observabilidad) | Un .log por servicio con rotación de 14 días | `logs/pipeline.log` (JSON por paso) y la misma información en `ops.corridas` | Un solo archivo y una tabla son más fáciles de revisar en la demostración; el dashboard lee la tabla. |
| 9 | 7c (`dim_tiempo`) | Se pre-carga de nov 2025 a ene 2027 | Se pre-carga de nov 2025 a dic 2027 | Rango fijo para que correr dos veces no agregue horas, con margen para todo 2027. |
| 10 | 9 (riesgos) | Leer los términos de uso de Binance en la semana 1 | Se leyeron y quedaron documentados en [fuentes_y_terminos.md](fuentes_y_terminos.md) | Comentario de Oscar Senday: debía validarse la fuente antes de construir. El uso académico está permitido explícitamente. |
| 11 | 9 (reproducibilidad) | 5 comandos o menos | 3 comandos: `git clone`, `cd`, `docker compose up -d --build` | La primera corrida y el programador arrancan solos con el servicio `pipeline`. |
| 12 | 9 (pruebas) | Pruebas en `sql/checks/` (huecos, duplicados, nulos, rangos) | 10 pruebas en `sql/checks/` con severidad error o aviso, más pytest que comprueba que cada una atrapa su fila mala | Las pruebas con severidad error revierten la corrida; las de aviso solo se registran. |

## Lo que se sostuvo del RFC

- Las cinco preguntas de negocio, las cuatro tablas de hechos con su grano y SCD tipo 2 en `dim_cliente`.
- Umbrales de P3: ALERTA desde 80 % del límite y REBASADO desde 100 %.
- Exposición valuada con el cierre de la última vela; foto horaria en `fact_exposicion_hora` y
  vista `exposicion_actual` para la hora en curso.
- Idempotencia por llaves primarias y `ON CONFLICT`, candado de Postgres y APScheduler con
  `max_instances=1`.
- Propuesta A (Python + SQL + Postgres + Streamlit) en lugar de Airflow + dbt + Metabase.
