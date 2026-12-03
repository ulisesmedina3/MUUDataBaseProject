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

“Car Tracking” is a system for tracking vehicles in a geographic area and presenting geospatial information 
and dashboard analytics. Phase I provides the PostgreSQL/PostGIS database, Phase II exposes its data 
through a FastAPI REST API, and Phase III implements a Streamlit web interface. The required end-to
end flow is: cloud-hosted Streamlit frontend → cloud-hosted REST API → cloud-hosted PostgreSQL/PostGIS database.

The system stores and processes vehicle tracking data using:

* PostgreSQL 17
* PostGIS extension
* Python 

All geometries are stored in WGS84 (SRID 4326).

The database is hosted in Render.

## Live services

| Service | URL / details |
| --- | --- |
| Frontend | <https://muu-webservice.onrender.com> |
| REST API base URL | <https://muudatabaseproject.onrender.com/api/v1> |
| Interactive API docs | <https://muudatabaseproject.onrender.com/docs> |

### Database service

The production database is a managed **Render PostgreSQL 17** service with the
**PostGIS** extension. The API connects using the database hostname and port
shown in the Render dashboard (`PGHOST` and `PGPORT`). The service hostname,
database name, and credentials are private and not published here; retrieve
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
The `.env` file is ignored by Git and loaded locally with `python-dotenv`.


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
| `PGSSLMODE` | PostgreSQL SSL mode; defaults to `require` |
| `MUU_API_BASE_URL` | REST API base URL; defaults to the live API URL above |
| `PORT` | Port used by the API host; defaults to `5000` locally |

The API and ETL read database settings from environment variables. 
In Render, to configure the database variables use the API service's **Environment** settings. 
For frontend hosting, edit `MUU_API_BASE_URL` in the frontend service's environment
settings.

## Deployment

### REST API on Render

1. In Render, create or select the PostgreSQL service and enable PostGIS.
2. Create a **Web Service** connected to this repository.
3. Set the service root directory to the repository root.
4. Set the build command to `pip install -r requirements.txt`.
5. Set the start command to:

   ```text
   uvicorn api.v1.main:app --host 0.0.0.0 --port $PORT
   ```

6. In the service's **Environment** settings, add `PGHOST`, `PGPORT`,
   `PGDATABASE`, `PGUSER`, `PGPASSWORD`, and `PGSSLMODE`. Copy the connection
   values from the Render database dashboard. Mark `PGPASSWORD` as secret; do
   not commit credentials to the repository.

### Streamlit frontend

1. In Render, create a **Web Service** connected to this repository.
2. Set the service root directory to the repository root and use
   `requirements.txt` to install dependencies.
3. Set the build command to `pip install -r requirements.txt`.
4. Set the start command to:

   ```text
   streamlit run web_application/main.py --server.address 0.0.0.0 --server.port $PORT
   ```

Set `MUU_API_BASE_URL` to
`https://muudatabaseproject.onrender.com/api/v1` in the frontend service's
environment settings.

## Loading the dataset

`ETL/main.py` creates the schema (including the PostGIS extension) and loads
Parquet data from `phase1_official_dataset` in dependency order. 

```powershell
py ETL/main.py
```

## Login users table

To create the login table separately:

```powershell
py ETL/create_users_table.py
```

The script creates a `users` table with a unique username, a `password_hash`
column, and a creation timestamp.
