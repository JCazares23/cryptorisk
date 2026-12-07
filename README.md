# CryptoRisk

Proyecto final de Ingeniería de Datos (individual) - Jose Diego Cazares Minjares.

Flujo de datos de punta a punta para **Laura**, analista de riesgos de un broker ficticio de
criptomonedas con 500 clientes. Une precios reales por hora de cinco criptomonedas (API pública
de Binance) con un catálogo sintético de clientes y un flujo sintético de órdenes, calcula la
exposición de cada cliente contra su límite, pronostica la volatilidad de las siguientes 24 horas
y lo muestra en un dashboard.

Laura lo usa para decidir a qué clientes reducirles límites o pedirles que bajen posiciones antes
de que una caída se convierta en pérdidas.

## Cómo correrlo desde cero

Requisitos: Docker Desktop y Git.

```bash
git clone https://github.com/JCazares23/cryptorisk.git
cd cryptorisk
docker compose up -d --build
```

Eso es todo. El servicio `pipeline` crea las tablas, descarga un año de velas (unos 2 minutos la
primera vez), carga clientes y posiciones, y después corre el flujo cada 15 minutos. El servicio
`generator` deja un archivo nuevo de órdenes cada 5 minutos.

- Dashboard: http://localhost:8501
- Postgres (opcional, para consultar): `127.0.0.1:5433`, usuario/clave/base `cryptorisk`
- Logs: `logs/pipeline.log` (una línea JSON por paso) y `docker compose logs -f pipeline`

El archivo `.env` es opcional: si no existe se usan los valores de `.env.example`. Las credenciales
son solo para la base local de la demostración y el puerto se publica únicamente en `127.0.0.1`.

### Comandos útiles

```bash
# una corrida manual (si el programador ya esta corriendo, el candado evita que se encimen)
docker compose exec pipeline python -m cryptorisk.run pipeline

# dejar un archivo nuevo de ordenes (ultimos 5 minutos)
docker compose exec pipeline python -m cryptorisk.run generar

# registro de las ultimas 2 corridas: cada paso con hora y filas leidas, escritas y rechazadas
docker compose exec pipeline python -m cryptorisk.run log

# filas y hash de cada tabla de gold (para comprobar que una segunda corrida no cambia nada)
docker compose exec pipeline python -m cryptorisk.run huella
```

### Sin Docker (desarrollo)

```bash
uv sync                                   # instala dependencias desde uv.lock
docker compose up -d postgres             # solo la base
uv run python -m cryptorisk.run pipeline
uv run streamlit run dashboard/app.py
uv run pytest
```

## Arquitectura

![Diagrama del flujo](docs/diagrama_flujo.png)

| Capa | Esquema | Qué guarda |
|------|---------|------------|
| Bronze | `bronze` | Los datos tal como llegan (JSON o texto), con la hora de carga y el `run_id`. Nunca se modifican. |
| Silver | `silver` | Datos tipados, validados y sin duplicados. Las filas malas van a `silver.rechazos` con su motivo. |
| Gold | `gold` | Modelo estrella (4 dimensiones, 4 hechos), evaluación del modelo y una vista por pregunta de negocio. |
| Control | `ops` | Checkpoints, archivos ya cargados y el registro de corridas. |

### Fuentes

| Fuente | Tipo | Cómo llega | Carga incremental |
|--------|------|-----------|-------------------|
| Velas de 1 hora de BTC, ETH, SOL, XRP y BNB | Real (Binance) | API pública `data-api.binance.vision`, sin clave | Checkpoint por símbolo: última vela guardada |
| Catálogo de clientes `data/clients.csv` | Sintético (semilla 42) | CSV | Se carga solo si cambia su sha256 |
| Posiciones iniciales `data/positions_seed.csv` | Sintético (semilla 42) | CSV | Igual que clientes |
| Órdenes `landing/orders/*.jsonl` | Sintético | Archivos JSONL que deja el generador | Solo los archivos que no están en `ops.archivos_cargados` |

### Preguntas de negocio (vistas en gold)

| # | Pregunta | Vista |
|---|----------|-------|
| P1 | ¿Qué criptomonedas van a estar más volátiles en las próximas 24 horas? | `gold.p1_volatilidad_esperada` |
| P2 | ¿Cuánta exposición en dólares tienen hoy los clientes en cada criptomoneda? | `gold.p2_exposicion_por_activo` |
| P3 | ¿Qué clientes ya rebasaron su límite o están a punto de hacerlo? | `gold.p3_clientes_limite` |
| P4 | ¿Qué segmentos y perfiles concentran más exposición en las 2 criptos más volátiles? | `gold.p4_concentracion_segmento` |
| P5 | ¿Cada hora, cuánto operan los clientes comparado con el volumen del mercado? | `gold.p5_volumen_vs_mercado` |

### Modelo de datos

| Tabla de hechos | Grano |
|-----------------|-------|
| `fact_velas_hora` | Una criptomoneda en una hora cerrada |
| `fact_ordenes` | Una orden única (`order_id` sin duplicados) |
| `fact_exposicion_hora` | Un cliente y una criptomoneda al cierre de una hora (foto periódica) |
| `fact_pronostico_volatilidad` | Un pronóstico por criptomoneda, hora de emisión y modelo |

`dim_cliente` es **SCD tipo 2** para segmento, perfil de riesgo y límite: si cambian se cierra la
versión actual y se abre otra, así P3 compara cada hora contra el límite que tenía el cliente en
esa hora. País y fecha de alta se sobrescriben (tipo 1). Para probarlo: cambiar el límite de un
cliente en `data/clients.csv` y correr el flujo.

## Requisitos del proyecto y dónde se cumplen

| Requisito | Dónde |
|-----------|-------|
| Flujo de punta a punta con `docker compose up` y dependencias en uv | `docker-compose.yml`, `Dockerfile`, `pyproject.toml`, `uv.lock` |
| Almacén en capas, cada una en su esquema | `sql/migraciones/001_esquemas.sql` a `005_gold.sql` |
| Carga incremental e idempotente con punto de control | `ops.checkpoints`, `ops.archivos_cargados`; demostración abajo |
| Transformación en archivos versionados, uno por tabla, en orden de dependencias | `sql/silver/*.sql`, `sql/gold/*.sql`; el orden lo arma `src/cryptorisk/transformar.py` con el comentario `-- depende:` de cada archivo |
| Al menos 5 pruebas que buscan filas malas | 10 pruebas en `sql/checks/` + `tests/test_pruebas_calidad.py` comprueba que cada una atrapa su fila mala |
| Qué hace el flujo cuando algo falla y por qué | [docs/manejo_de_fallos.md](docs/manejo_de_fallos.md) |
| Registro de corridas | `ops.corridas` y `logs/pipeline.log`; comando `run log`; pestaña "Salud del flujo" |

## Demostración: incremental e idempotente

```bash
docker compose exec pipeline python -m cryptorisk.run generar     # llegan ordenes nuevas
docker compose exec pipeline python -m cryptorisk.run pipeline    # lee solo el archivo nuevo
docker compose exec pipeline python -m cryptorisk.run huella      # foto de gold
docker compose exec pipeline python -m cryptorisk.run pipeline    # misma carga otra vez: 0 filas nuevas
docker compose exec pipeline python -m cryptorisk.run huella      # misma foto de gold
docker compose exec pipeline python -m cryptorisk.run log         # registro de las dos corridas
```

En la segunda corrida todos los pasos leen 0 filas nuevas y la huella de gold es idéntica.
(Si entre las dos corridas cierra una hora nueva en Binance, la segunda corrida carga esa vela:
eso es dato nuevo, no un duplicado.)

## Modelo de volatilidad

Se comparan cuatro modelos con validación walk-forward (`TimeSeriesSplit`, 5 pliegues, 24 horas de
separación para que el objetivo no se filtre): referencia ingenua (las últimas 24 h se repiten),
EWMA de RiskMetrics (λ = 0.94), Ridge y HistGradientBoosting sobre variables tipo HAR
(volatilidad de 6 h, 24 h y 168 h, rango de Parkinson, volumen relativo, volatilidad de BTC y
hora del día). Se publica el de menor MAE; si ninguno le gana a la ingenua se publica la ingenua,
así P1 y P4 nunca dependen de un modelo peor que la referencia.

Resultado con el año de datos al 6 de diciembre de 2026 (MAE de la volatilidad de 24 h):

| Modelo | MAE | Mejora contra la ingenua |
|--------|-----|--------------------------|
| ridge (publicado) | 0.00805 | 17.1 % |
| hist_gb | 0.00852 | 12.2 % |
| ewma | 0.00916 | 5.6 % |
| ingenua | 0.00971 | - |

## Estructura del repositorio

```
cryptorisk/
├── docker-compose.yml          # postgres, pipeline, generator, dashboard
├── Dockerfile                  # una imagen para los tres servicios de Python
├── pyproject.toml / uv.lock    # dependencias con versiones fijas
├── .env.example                # configuracion (se copia a .env, opcional)
├── data/                       # clients.csv y positions_seed.csv (sinteticos, semilla 42)
├── generators/                 # generadores de clientes, posiciones y simulador de ordenes
├── landing/orders/             # aqui deja el generador los archivos .jsonl
├── sql/
│   ├── migraciones/            # esquemas y tablas (bronze, silver, gold, ops)
│   ├── silver/                 # una transformacion por tabla
│   ├── gold/                   # dimensiones, hechos y vistas P1-P5
│   └── checks/                 # pruebas de calidad (filas malas)
├── src/cryptorisk/
│   ├── run.py                  # linea de comandos
│   ├── pipeline.py             # orden de la corrida y manejo de fallos
│   ├── transformar.py          # ejecuta los SQL en orden de dependencias
│   ├── pruebas_calidad.py      # corre sql/checks
│   ├── registro.py             # registro de corridas
│   ├── generador.py            # archivos de ordenes
│   ├── ingesta/                # velas, CSV y ordenes hacia bronze
│   └── modelo/                 # variables y modelo de volatilidad
├── dashboard/app.py            # Streamlit
├── tests/                      # pytest
├── docs/                       # diagrama, cambios contra el RFC, fallos y fuentes
└── samples/                    # muestras reales de la Tarea 5
```

## Documentos

- [Cambios respecto al RFC](docs/cambios_vs_rfc.md)
- [Manejo de fallos](docs/manejo_de_fallos.md)
- [Fuentes de datos y términos de uso](docs/fuentes_y_terminos.md)

> Los datos de clientes y órdenes son sintéticos; no describen personas reales. Los datos de
> mercado provienen de Binance; este proyecto no tiene relación con Binance ni está respaldado por ella.
