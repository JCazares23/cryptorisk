# CryptoRisk

Proyecto final de Ingeniería de Datos (individual).

Flujo de datos de punta a punta que une precios reales de mercado (API pública de Binance, velas de 1 hora) con clientes y órdenes sintéticas, calcula la exposición por cliente y criptomoneda, pronostica la volatilidad de las siguientes 24 horas y lo presenta en un dashboard de riesgos.

## Estado

En diseño (RFC en revisión). Estructura actual:

```
cryptorisk/
├── data/clients.csv        # catálogo sintético de 500 clientes (semilla fija)
├── generators/clients.py   # genera el catálogo de clientes
├── generators/orders.py    # simulador de órdenes con defectos controlados
└── samples/                # muestras reales usadas en la propuesta (Tarea 5)
```

> Datos de clientes y órdenes son sintéticos; no describen personas reales.
