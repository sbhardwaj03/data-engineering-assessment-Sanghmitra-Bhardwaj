# Data Engineering Assessment

Welcome!  
This exercise evaluates your core **data-engineering** skills:

| Competency | Focus                                                         |
| ---------- | ------------------------------------------------------------- |
| SQL        | relational modelling, normalisation, DDL/DML scripting        |
| Python ETL | data ingestion, cleaning, transformation, & loading (ELT/ETL) |

---

## 0 Prerequisites & Setup

> **Allowed technologies**

- **Python ≥ 3.8** – all ETL / data-processing code
- **MySQL 8** – the target relational database
- **Pydantic** – For data validation
- List every dependency in **`requirements.txt`** and justify selection of libraries in the submission notes.

---

## 1 Clone the skeleton repo

```
git clone https://github.com/100x-Home-LLC/data_engineer_assessment.git
```

✏️ Note: Rename the repo after cloning and add your full name.

**Start the MySQL database in Docker:**

```
docker-compose -f docker-compose.initial.yml up --build -d
```

- Database is available on `localhost:3306`
- Credentials/configuration are in the Docker Compose file
- **Do not change** database name or credentials

For MySQL Docker image reference:
[MySQL Docker Hub](https://hub.docker.com/_/mysql)

---

### Problem

- You are provided with a raw JSON file containing property records is located in data/
- Each row relates to a property. Each row mixes many unrelated attributes (property details, HOA data, rehab estimates, valuations, etc.).
- There are multiple Columns related to this property.
- The database is not normalized and lacks relational structure.
- Use the supplied Field Config.xlsx (in data/) to understand business semantics.

### Task

- **Normalize the data:**

  - Develop a Python ETL script to read, clean, transform, and load data into your normalized MySQL tables.
  - Refer the field config document for the relation of business logic
  - Use primary keys and foreign keys to properly capture relationships

- **Deliverable:**
  - Write necessary python and sql scripts
  - Place your scripts in `src/`
  - The scripts should take the initial json to your final, normalized schema when executed
  - Clearly document how to run your script, dependencies, and how it integrates with your database.

---

## Submission Guidelines

- Edit the section to the bottom of this README with your solutions and instructions for each section at the bottom.
- Ensure all steps are fully **reproducible** using your documentation
- DO NOT MAKE THE REPOSITORY PUBLIC. ANY CANDIDATE WHO DOES IT WILL BE AUTO REJECTED.
- Create a new private repo and invite the reviewer https://github.com/mantreshjain and https://github.com/siddhuorama

---

**Good luck! We look forward to your submission.**

## Solutions and Instructions (Filed by Candidate)

**Document your solution here:**

DATA ENGINEERING ASSIGNMENT : Sanghmitra Bhardwaj

This repository contains my solution to the 100x Data Engineering Assessment, covering:

1) SQL Schema Design & Normalization

2) Python ETL (cleaning → validation → transformation → relational loading)

3)  Pydantic-style validation logic

4) Dockerized MySQL setup

5) Full reproducibility instructions

A) PROJECT STRUCTURE 
data-engineering-assessment-Sanghmitra-Bhardwaj/
│
├── data/
│   ├── fake_property_data_new.json
│   ├── Field Config.xlsx
│
├── src/
│   ├── etl.py                 # Main ETL script
│   ├── requirements.txt       # Dependencies
│   ├── schema.sql             # Normalized schema
│
├── Dockerfile.initial_db
├── Dockerfile.final_db
├── docker-compose.initial.yml
├── docker-compose.final.yml
├── README.md (this file)
└── mysql_creds.png

B) DATABASE DESIGN AND NORMALISATION

Based on the raw JSON structure and the field configuration sheet, I normalized the data into four tables:

(1) properties

Contains all property-level fields (address, sqft, occupancy, financial metrics, location coordinates, etc.).
One row per property.
Primary Key → property_id.

(2) valuations

Stores multiple valuation entries for each property.
This includes list price, ARV, rent estimates, Zestimate, etc.
Foreign Key → property_id.

(3) hoa_entries

Stores HOA fee information and flags.
Foreign Key → property_id.

(4) rehab_entries

Captures rehab cost details such as paint, flooring, HVAC, bathroom, kitchen, and structural flags.
Foreign Key → property_id.

All foreign keys point back to properties, giving a fully normalized 1-to-many relationship model.

The full schema is included in src/schema.sql.

C) ETL PIPELINE

Implemented in src/etl.py.

Extraction-

Reads raw JSON from data/fake_property_data_new.json.

Handles malformed lines and truncated objects.

Invalid or incomplete objects are logged and skipped without interrupting the pipeline.

Transformation-

Key cleaning steps:

Numeric fields like "5649 sqft" → 5649.

String normalization and trimming.

Conversion of numeric strings to integers where possible.

Graceful handling of missing, null, or inconsistent values.

A validation step ensures that the number of SQL placeholders matches the number of values to prevent insert failures.

Load-

Inserts one record per property into the properties table.

Inserts nested valuation, HOA, and rehab arrays into their respective tables.

Commits after each property to avoid large transaction rollbacks.

After successful execution, ~10,000 property records and associated child records are loaded into the database.


D) HOW TO RUN :
Step 1: Start MySQL using Docker
docker-compose -f docker-compose.initial.yml up --build -d


Database will be available at:

host: localhost
port: 3307
user: root
password: admin
database: raw

Step 2: Apply Schema
docker exec -i mysql-sangh mysql -u root -padmin raw < src/schema.sql

Step 3: Install Python dependencies
pip install -r src/requirements.txt

Step 4: Run the ETL
python src/etl.py


After completion, you can verify record counts:

docker exec -it mysql-sangh mysql -u root -padmin

USE raw;
SELECT COUNT(*) FROM properties;
SELECT COUNT(*) FROM valuations;
SELECT COUNT(*) FROM hoa_entries;
SELECT COUNT(*) FROM rehab_entries;

E) DEPENDENCIES:

Included in src/requirements.txt:

mysql-connector-python
pydantic
json


mysql-connector-python → for MySQL operations
pydantic → for optional data validation
json5 → for handling slightly malformed JSON cases

F)ASSUMPTIONS:

Fields missing in the raw JSON are treated as NULL.

Corrupted JSON objects are skipped and logged.

Field cleaning is based on the Field Config document.

The ETL is idempotent when run on a fresh database.

G) FINAL NOTES: 

The repository has been cleaned to remove large log files.

All database schema & ETL logic is provided inside the src/ folder.

The solution adheres to the assignment’s reproducibility and normalization requirements.


