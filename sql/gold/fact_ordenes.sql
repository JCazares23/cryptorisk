-- tabla: gold.fact_ordenes
-- depende: silver.ordenes, gold.dim_cliente, gold.dim_activo, gold.dim_canal, gold.dim_tiempo
-- Grano: una orden unica. El cliente se une con la version vigente en event_time.
WITH pendientes AS (
    SELECT s.*
    FROM silver.ordenes s
    WHERE NOT EXISTS (SELECT 1 FROM gold.fact_ordenes f WHERE f.order_id = s.order_id)
),
insertadas AS (
    INSERT INTO gold.fact_ordenes (order_id, tiempo_key, cliente_key, activo_key, canal_key, side,
                                   order_type, status, quantity, price, notional_usd, signed_qty,
                                   event_time, es_tardio)
    SELECT p.order_id, t.tiempo_key, c.cliente_key, a.activo_key, ca.canal_key, p.side,
           p.order_type, p.status, p.quantity, p.price, p.notional_usd, p.signed_qty,
           p.event_time, p.es_tardio
    FROM pendientes p
    JOIN gold.dim_tiempo t ON t.ts_hora = date_trunc('hour', p.event_time)
    JOIN gold.dim_cliente c
      ON c.client_id = p.client_id
     AND p.event_time >= c.valido_desde
     AND p.event_time < c.valido_hasta
    JOIN gold.dim_activo a ON a.symbol = p.symbol
    JOIN gold.dim_canal ca ON ca.canal = p.channel
    ON CONFLICT (order_id) DO NOTHING
    RETURNING 1
)
SELECT (SELECT count(*) FROM pendientes),
       (SELECT count(*) FROM insertadas),
       (SELECT count(*) FROM pendientes) - (SELECT count(*) FROM insertadas);
