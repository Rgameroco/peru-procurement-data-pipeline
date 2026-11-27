# Pipeline de contrataciones públicas del Perú (OCDS) en AWS

Lakehouse de punta a punta sobre los **datos abiertos de contrataciones del Estado peruano**
(más de 2.7 millones de procesos desde 2003). Ingesta en Python, capas bronze/silver/gold en
S3, transformaciones con **AWS Glue (PySpark)** y **dbt**, consultas en **Athena**,
orquestación con **Airflow** e infraestructura como código con **AWS CDK**.

El código de Python sigue **arquitectura hexagonal** y **Domain-Driven Design**. Está cubierto
por **pruebas unitarias y de integración con pytest**, que corren en segundos y sin necesitar AWS.

> 🚧 **Estado:** v0.2. El código, las pruebas y la infraestructura están escritos. Falta el
> despliegue en AWS y el dashboard (ver [Roadmap](#roadmap)).

---

## 1. El problema de negocio

Una fintech que financia a **proveedores del Estado** (factoring o capital de trabajo)
necesita detectar a tiempo qué empresas **acaban de ganar una buena pro y todavía no firman
contrato**. Esas son las que más necesitan liquidez para cumplir.

El pipeline construye esa señal todos los días, a partir de datos públicos:

- en el dominio, como regla de negocio: `ContractingProcess.awards_without_contract()`;
- en la capa gold, como tabla analítica: `mart_supplier_financing_pipeline` (dbt).

## 2. Arquitectura de datos

```mermaid
flowchart LR
    A[OCP Data Registry<br/>OECE · JSONL.gz anual] -->|ingest| B[(S3 bronze<br/>crudo, inmutable)]
    B -->|Glue · PySpark| C[(S3 silver<br/>Parquet por año)]
    C -->|Glue Crawler| D[Glue Data Catalog]
    D -->|dbt-athena| E[(S3 gold<br/>Iceberg)]
    E --> F[Athena / Dashboard]
    G[Airflow · DAG diario] -.orquesta.-> B & C & D & E
```

| Capa | Contenido | Formato |
|---|---|---|
| **bronze** | Archivo original, por año y fecha de ingesta (`year=/ingest_date=`) | JSONL.gz |
| **silver** | `tenders`, `awards`, `award_suppliers`, `contracts`, `parties` | Parquet particionado por `year` |
| **gold** | `fct_awards`, `dim_suppliers`, `mart_supplier_financing_pipeline` | Iceberg (dbt) |

## 3. Arquitectura del código: hexagonal + DDD

```mermaid
flowchart TB
    subgraph IN[Adaptadores de entrada]
        CLI[CLI] 
        DAG[DAG de Airflow]
        GLUE[Job de Glue]
    end
    subgraph APP[Aplicación]
        UC1[IngestAnnualDataset]
        UC2[BuildSilverTables]
        PORTS{{Puertos<br/>DatasetSource · RawDataStore<br/>ProcessReader · SilverTableWriter}}
    end
    subgraph DOM[Dominio]
        AGG[ContractingProcess<br/>Tender · Award · Contract · Party · Money]
    end
    subgraph OUT[Adaptadores de salida]
        HTTP[OcdsRegistrySource]
        LOCAL[LocalRawStore / S3RawStore]
        ACL[JsonlGzipProcessReader<br/>+ release_translator]
        PQ[ParquetSilverWriter]
    end
    CLI & DAG --> UC1 & UC2
    UC1 & UC2 --> PORTS
    UC2 --> AGG
    HTTP & LOCAL & ACL & PQ -. implementan .-> PORTS
    ACL --> AGG
    GLUE --> ACL
```

Las dependencias apuntan **siempre hacia adentro**: el dominio no importa nada externo, la
aplicación solo conoce el dominio y sus puertos, y los adaptadores conocen ambos.

| Capa | Carpeta | Responsabilidad |
|---|---|---|
| **Dominio** | `src/ocds_pipeline/domain/` | Entidades inmutables y reglas de negocio. `ContractingProcess` es la raíz del agregado (un OCID). No conoce OCDS, Parquet ni AWS. |
| **Aplicación** | `src/ocds_pipeline/application/` | Casos de uso (`IngestAnnualDataset`, `BuildSilverTables`) y los **puertos** (`Protocol`) que necesitan. |
| **Adaptadores** | `src/ocds_pipeline/adapters/` | Implementaciones concretas: HTTP, disco local, S3, JSONL, Parquet y CLI. |
| **Composición** | `src/ocds_pipeline/bootstrap.py` | El único lugar donde se conectan adaptadores con casos de uso. |

### Decisiones de diseño

- **Capa anticorrupción** (`adapters/ocds/release_translator.py`): todo el conocimiento del
  formato OCDS (`tenderPeriod`, `awardID`, `dateSigned`…) vive en un solo archivo. Si la
  fuente cambia, el dominio no se entera.
- **Modelo de persistencia separado** (`adapters/silver/silver_tables.py`): la forma de las
  tablas silver la comparten el escritor local y el job de Glue, así ambos producen lo mismo.
- **Funciones pequeñas con un solo propósito** y nombres que explican la intención
  (`_tender_publication_date`, `_ensure_year_is_available`, `_write_atomically`).
- **Bronze inmutable y escritura atómica:** una descarga cortada nunca deja un archivo a medias.
- **Procesamiento por lotes:** memoria acotada aunque el archivo tenga cientos de miles de procesos.
- **Sobrescritura dinámica de particiones** en Glue: reprocesar 2025 no toca 2024.
- **Costos controlados:** Athena limitado a 10 GB por consulta, resultados que expiran a los
  7 días y bronze pasa a S3 Infrequent Access a los 30 días.
- **Seguridad:** bucket privado, cifrado y solo HTTPS; el rol de Glue solo accede a su bucket.

## 4. Estructura del repositorio

```
src/ocds_pipeline/
├── domain/                 modelo y reglas de negocio
├── application/            casos de uso y puertos
├── adapters/
│   ├── cli/                entrada: línea de comandos
│   ├── ocds/               lectura JSONL + capa anticorrupción OCDS
│   ├── source/             descarga desde el OCP Data Registry
│   ├── storage/            bronze en disco local o S3
│   └── silver/             tablas silver en Parquet
└── bootstrap.py            raíz de composición
glue/                       job de Glue (adaptador Spark)
dbt/                        modelos staging y marts (dbt-athena)
infra/                      stack de AWS CDK
airflow/dags/               DAG diario
tests/
├── unit/                   dominio, aplicación y adaptadores (con dobles en memoria)
└── integration/            adaptadores contra archivos reales temporales
```

## 5. Pruebas

```bash
pip install -e ".[dev]"
pytest -q
```

- **Unitarias** (`tests/unit/`): reglas del dominio, traducción OCDS, aplanado a tablas y casos
  de uso con **dobles en memoria** (sin red, sin disco, sin AWS).
- **Integración** (`tests/integration/`): lectura de JSONL.gz, escritura Parquet particionada y
  escritura atómica en disco, usando carpetas temporales.
- **CI** (GitHub Actions): pytest en Python 3.10 y 3.12, y `dbt parse` para validar los modelos.

## 6. Cómo ejecutarlo

### Local, sin AWS (gratis)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# Descarga ~150 MB y procesa una muestra de 5,000 procesos
python -m ocds_pipeline ingest --year 2025
python -m ocds_pipeline transform data/bronze/ocds/year=2025/ingest_date=<fecha>/2025.jsonl.gz --limit 5000
```

### En AWS

```bash
cd infra && pip install -r requirements.txt
npx aws-cdk deploy            # imprime LakeBucketName, GlueJobName y CrawlerName

pip install -e ".[aws]"
python -m ocds_pipeline ingest --year 2025 --bucket <LakeBucketName>   # imprime la ruta s3:// del archivo

# Glue procesa el archivo exacto de la ingesta (no todo bronze), para no duplicar días
aws glue start-job-run --job-name peru-procurement-bronze-to-silver \
    --arguments '{"--bronze_path":"<ruta s3:// impresa por ingest>"}'
aws glue start-crawler --name peru-procurement-silver-crawler

cd dbt && pip install dbt-athena-community
cp profiles.example.yml ~/.dbt/profiles.yml   # completar el nombre del bucket
dbt build
```

Para borrar todo: `npx aws-cdk destroy`.

### Orquestación con Airflow

El DAG `airflow/dags/peru_procurement_pipeline.py` encadena ingesta → Glue → Crawler → dbt.
Antes de activarlo:

1. Instala el paquete en el entorno de Airflow. En Amazon MWAA, genera el wheel con
   `pip wheel . --no-deps -w dist/` y agrégalo al `requirements.txt` del entorno, junto con
   `requests`, `pyarrow` y `boto3`.
2. Crea las variables `lake_bucket`, `glue_job_name`, `crawler_name` y `dbt_project_dir` con los
   valores que imprime `cdk deploy`.

## Roadmap

- [x] Dominio, casos de uso y adaptadores con arquitectura hexagonal
- [x] Pruebas unitarias y de integración con pytest, y CI en GitHub Actions
- [x] Job de Glue, stack de CDK, modelos dbt y DAG de Airflow
- [ ] Despliegue y primera carga completa (2023–2026)
- [ ] Dashboard (QuickSight o Streamlit) sobre `mart_supplier_financing_pipeline`
- [ ] Pruebas de calidad de datos (RUC duplicados, contratos sin award)
- [ ] Carga incremental diaria en lugar de recarga anual

## Fuente y licencia

- **Datos:** contrataciones del **OECE (antes OSCE)**, publicadas en el
  [OCP Data Registry](https://data.open-contracting.org/en/publication/135) bajo licencia
  **CC BY 4.0**. Fuente original: [contratacionesabiertas.oece.gob.pe](https://contratacionesabiertas.oece.gob.pe/descargas).
- **Código:** licencia MIT.

Autor: **Ricardo Gamero** · [LinkedIn](https://www.linkedin.com/in/ricardo-alberto-gamero-coronado-294154168) · [Portafolio](https://rgameroco.github.io)
