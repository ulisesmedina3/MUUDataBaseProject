<div align="center">

# Car Tracking System

CIIC 4060 / ICOM 5016 – Introduction to Database Systems                         
Department of Electrical and Computer Engineering                              
University of Puerto Rico, Mayagüez Campus                                  
Spring 2026

</div>


## Team Information

**Team Name:** MUU

| Full Name                | Email                                                           |
| ------------------------ | --------------------------------------------------------------- |
| Michael Martinez Curbelo | [michael.martinez21@upr.edu](mailto:michael.martinez21@upr.edu) |vehicle, trip, vehicle_assigment
| Ulises L. Medina Hurtado | [ulises.medina3@upr.edu](ulises.medina3@upr.edu)                |road-segment, location-ping
| Uziel J. López Cruz      | [uziel.lopez@upr.edu](mailto:uziel.lopez@upr.edu)               |parking-area, driver
      

## Project Overview

Phase I focuses on the design and implementation of the database schema and the development of an ETL pipeline.

The system stores and processes vehicle tracking data using:

* PostgreSQL 17
* PostGIS extension
* Python (ETL implementation)

All geometries are stored in WGS84 (SRID 4326).

The database is hosted in Render as required by the project specifications.

## Live services

| Service | URL / details |
| --- | --- |
| Frontend | **Live URL not recorded in this repository.** Add the deployed Streamlit URL here. |
| REST API base URL | <https://muudatabaseproject.onrender.com/api/v1> |
| API health check | <https://muudatabaseproject.onrender.com/health> |
| Interactive API docs | <https://muudatabaseproject.onrender.com/docs> |

### Database service

The API uses the project's managed **Render PostgreSQL 17** database with the
**PostGIS** extension. The currently configured service details are:

| Setting | Value |
| --- | --- |
| Provider | Render PostgreSQL |
| Host | `dpg-db4o9b942hec73ecq3t0-a.oregon-postgres.render.com` |
| Port | `5432` |
| Database | `muu_me05` |
| SSL mode | `require` |

Use the Render dashboard's connection details for the current host and database
credentials. Never put database passwords, API keys, or other secrets in this
README, source files, or `.env.example`. The database username and password belong
in the service's environment-variable settings.

## Local development

From the repository root, create a virtual environment and install dependencies:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and fill in the database values from the Render dashboard only if you
intend to run the API or ETL locally. `.env` is ignored by Git and loaded locally
with `python-dotenv`; do not commit it or share it. The frontend can use the
deployed API without database credentials.

### Run the frontend

From the repository root:

```powershell
py -m streamlit run phase3_web_app\main.py
```

Open <http://localhost:8501>. Streamlit's sidebar contains the available pages,
including **Latest Location Pings** and **Vehicle Breadcrumb**. The app defaults
to the live REST API. To point the supported map pages at a local API, set
`MUU_API_BASE_URL` in `.env`, for example:

```text
MUU_API_BASE_URL=http://127.0.0.1:5000/api/v1
```

### Run the REST API locally

The local API needs database access. Set the required database values in `.env`,
then run from the repository root:

```powershell
py -m uvicorn api.v1.main:app --host 127.0.0.1 --port 5000 --reload
```

Open <http://127.0.0.1:5000/docs> for the API documentation or
<http://127.0.0.1:5000/health> for its health check.

### Environment variables

Required by the API and ETL:

| Name | Purpose |
| --- | --- |
| `PGHOST` | PostgreSQL server hostname |
| `PGPORT` | PostgreSQL server port |
| `PGDATABASE` | Database name |
| `PGUSER` | Database username |
| `PGPASSWORD` | Database password; secret |

Optional:

| Name | Purpose |
| --- | --- |
| `PGSSLMODE` | PostgreSQL SSL mode; defaults to `require` |
| `MUU_API_BASE_URL` | REST API base URL; defaults to the live API URL above |

The API and ETL read database settings from environment variables. For local
development, put them in the ignored `.env` file. In Render, configure them in
the service's **Environment** settings. For frontend hosting, configure
`MUU_API_BASE_URL` in that host's environment/secrets settings.

## Deployment

### REST API on Render

1. Create or select the Render PostgreSQL service and enable PostGIS.
2. Create a Render **Web Service** connected to this repository.
3. Use the repository root as the service root directory.
4. Set the build command to `pip install -r requirements.txt`.
5. Set the start command to:

   ```text
   uvicorn api.v1.main:app --host 0.0.0.0 --port $PORT
   ```

6. Add `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`, and
   `PGSSLMODE` in the Render service's **Environment** settings. Use secret
   values from the Render dashboard; do not paste them into GitHub or this file.

### Streamlit frontend

Deploy `phase3_web_app/main.py` using Streamlit Community Cloud or the team's
chosen Streamlit host. Configure `MUU_API_BASE_URL` to
`https://muudatabaseproject.onrender.com/api/v1` (or the API deployment URL) in
the frontend service's environment settings. The live frontend URL is not
currently recorded in this repository; add it to the Live services table once
confirmed.

## Testing

Run a local syntax check from the repository root:

```powershell
py -m compileall -q api ETL phase3_web_app
```

Smoke-test the deployed API:

```powershell
Invoke-RestMethod https://muudatabaseproject.onrender.com/health
```

For a frontend smoke test, start Streamlit, open each map page, submit a
vehicle/time range on **Vehicle Breadcrumb**, and confirm the map and trip IDs
appear. The repository currently has no checked-in automated test suite.

## Loading the dataset

`ETL/main.py` creates the schema (including the PostGIS extension) and loads
Parquet data from `phase1_official_dataset` in dependency order. Only run it
against a database intended for initial data loading; it requires the database
environment variables listed above.

## Login users table

To create the login table separately, configure the database environment
variables in `.env`, then run this from the repository root:

```powershell
py ETL/create_users_table.py
```

The script creates a `users` table with a unique username, a `password_hash`
column, and a creation timestamp. Store only a securely generated password hash
(for example, Argon2id or bcrypt) in `password_hash`; never store plaintext
passwords. This script creates the table only—it does not create user accounts
or implement login and password verification.
