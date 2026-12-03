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
| Frontend | <https://muu-webservice.onrender.com> |
| REST API base URL | <https://muudatabaseproject.onrender.com/api/v1> |
| Interactive API docs | <https://muudatabaseproject.onrender.com/docs> |
| API health check | <https://muudatabaseproject.onrender.com/health> |

### Database service

The production database is a managed **Render PostgreSQL 17** service with the
**PostGIS** extension. The API connects using the database hostname and port
shown in the Render dashboard (`PGHOST` and `PGPORT`). The service hostname,
database name, and credentials are intentionally not published here; retrieve
them from Render when configuring a service. Connections use SSL by default
(`PGSSLMODE=require`).


## Local development

From the repository root, create a virtual environment and install dependencies:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
```

Create a local `.env` file only if you intend to run the API or ETL locally.
Set the database variables listed below using values from the Render dashboard.
The `.env` file is ignored by Git and loaded locally with `python-dotenv`; never
commit or share it. The frontend can use the deployed API without database
credentials.

### Run the frontend

From the repository root:

```powershell
py -m streamlit run web_application\main.py
```

Open <http://localhost:8501>. The app defaults to the live REST API. To point
the supported map pages at a local API, set `MUU_API_BASE_URL` in `.env`, for
example:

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
| `PORT` | Port used by the API host; defaults to `5000` locally |

The API and ETL read database settings from environment variables. For local
development, put them in the ignored `.env` file. In Render, configure the
database variables in the API service's **Environment** settings. For frontend
hosting, configure `MUU_API_BASE_URL` in the frontend service's environment
settings. Do not put database credentials in frontend settings.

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
   `PGSSLMODE` in the Render service's **Environment** settings. Use values
   from the Render dashboard; mark passwords as secret and never paste
   credentials into GitHub or this file.

### Streamlit frontend

Deploy the repository on the chosen Streamlit host with
`web_application/main.py` as the app entry point and `requirements.txt` as the
dependency file. For a Render Web Service, use `pip install -r requirements.txt`
as the build command and:

```text
streamlit run web_application/main.py --server.address 0.0.0.0 --server.port $PORT
```

Set `MUU_API_BASE_URL` to
`https://muudatabaseproject.onrender.com/api/v1` in the frontend service's
environment settings. The live frontend is <https://muu-webservice.onrender.com>.

## Testing

Run a local syntax check from the repository root:

```powershell
py -m compileall -q api ETL web_application
```

Smoke-test the deployed API:

```powershell
Invoke-RestMethod https://muudatabaseproject.onrender.com/health
```

For a frontend smoke test, run the frontend locally and open
<http://localhost:8501> (or use the live frontend URL above). Submit a
non-empty username on the placeholder login page, then confirm the username
appears in the sidebar and the **Log In** and **Sign Up** links are absent there.
Open the map pages and submit a vehicle/time range on **Vehicle Breadcrumb**;
confirm the map and trip IDs appear. Login is a UI placeholder and does not
authenticate users or validate passwords. The repository currently has no
checked-in automated test suite.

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
