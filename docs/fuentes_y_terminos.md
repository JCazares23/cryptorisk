# Fuentes de datos y términos de uso

## Binance (velas de 1 hora)

- Endpoint: `https://data-api.binance.vision/api/v3/klines` (sin clave).
- La documentación de Binance indica que esta URL es para datos públicos de mercado: "These URLs
  do not require any authentication (i.e. The API key is not necessary) and serve only public
  market data" (FAQ "Market Data Only URLs").
- Límites: `klines` pesa 2 por consulta y regresa hasta 1,000 velas. Los límites son por IP. Ante
  un 429 hay que esperar lo que indique `Retry-After`; si se insiste, Binance bloquea la IP (418).
  Un año de historia son 9 consultas por símbolo (45 en total), muy por debajo del límite.

### Términos de Binance Vision (datos de mercado)

Se leyó el documento *Binance Vision Dataset Terms* (data.binance.vision). Puntos que aplican al proyecto:

| Sección | Qué dice | Cómo se cumple |
|---------|----------|----------------|
| 3.1 | Los datos se ofrecen bajo licencia CC BY-NC-SA 4.0 (atribución, no comercial, compartir igual). | Uso académico, no comercial. Se cita a Binance como fuente. |
| 4.1 | Usos permitidos: "academic research, non-monetized open educational projects..." | Es un proyecto final de un curso universitario. |
| 4.2 a 4.4 | No se permite usarlos para trading en vivo, venderlos ni meterlos en productos comerciales. | No se opera, no se vende nada; los clientes y órdenes son ficticios. |
| 4.5 | Las obras derivadas que se redistribuyan deben dar atribución y conservar la misma licencia. | Las muestras de `samples/` y los resultados se publican con atribución a Binance y bajo CC BY-NC-SA 4.0. |
| 7.1 y 7.2 | Respetar los límites de uso y no hacer consultas automáticas que los evadan. | Consultas secuenciales, reintentos con espera y respeto de `Retry-After`. |
| 8.2 | No dar a entender que Binance respalda el proyecto. | Aviso en el README. |

## Clientes, posiciones y órdenes

Son sintéticos (generadores en `generators/`, semilla 42). No describen personas reales.
