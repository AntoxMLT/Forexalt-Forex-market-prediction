# **ForeXalt**


## Project goals 🎯

Predicting exchange rates using fundamental economic data.
Providing users with a quantitative tool based on fundamental analysis, as an alternative to technical (chartist) analysis.
Offering a data-driven framework for managing currency risk based on the model's forecasts.


# 🚀 Run the Project with Docker (SIMPLE GUIDE)

## Prerequisites
- **Docker Desktop** installed and running or
- **Docker engine in WSL Ubuntu**


## 1) Build the image
Run this from the **project root** (where the Dockerfile is located).

**If the file is named `conteneur.dockerfile`:**
```bash
docker build -t mdp-app -f conteneur.dockerfile .

## Open an interactive shell inside the containe:**
```bash
docker run --rm -it mdp-app

## Run your Python ("main") script via Poetry: **
```bash
docker run --rm -it mdp-app bash -lc "poetry run python src/main.py"
```

---

# Repository structure 🗃️

The repository is structured as follows : 

- **`data/`** 📂
    - Contains the datasets used for the project.
        - **'raw/'** 📂 : Original datasets dowloaded from FRED ans Eurostat API
        - **'processed/'** 📂 : cleaned and harmonized datasets ready for modeling
- **`documents/`** 📂
    - Includes documentation related to the project
        - `report_forexalt.docx` : Editable documentation detailing our product
        - `roadmap_forexalt.pdf` : The planning of this project
        - `forexalt_customer_presentation_sprint_1.pptx` : Presentation slides for the first sprint review
        - `logigramme_forexalt.png` : Diagram illustrating the interface logic
- **`src/`** 📂
    - Contains Python scripts for ForeXalt project.
        - **`analysis/`** 📂 : Scripts for exploratory data analysis and visualization
        - **`data_ingestion/`** 📂 : Scripts for API calls, data extraction and storage
        - **`interface/`** 📂 : Dashboard and visualisation layer for end users
        - **`models/`** 📂 : Machine leaning models and prideiction logic
        - **`preprocessing/`** 📂 : Data cleaning, transformation and feature engineering
        - `__init__.py` : Module initializer
        - `main.py` : Main entry to run the app
- **`tests/`** 📂 
    - Contains unit tests to ensure code reliability and robustness.
        - **`data_ingestion/`** 📂 : Tests for data collection and API connection
        - **`models/`** 📂 : Tests for model training and evaluation
        - **`preprocessing/`** 📂 : Tests for data transformation functions
        - `conftest.py` : Shared pytest configurationand fixtures
        - `main_test.py` : Tests the core functionalities in 'main.py'

- **`.dockerignore`** : Files excluded from Docker build context
- **`.gitattributes`** : Git configuration for consistent line endings and diffs
- **`.gitignore`** : Ignore temporary and environment-specific files
- **`gitlab-ci.yml`** : GitLab CI/CD configuration for automated testing and deployment
- **`Dockerfile`** : Docker image definition
- **`docker-compose.yml`** : Multi-container setup for local development
- **`README.md`** : A document describing the project's organization and usage
- **`poetry.lock`** : Locked dependencies (ensures reproducible environments)
- **`pyproject.toml`** : Project configuration and dependency management (Poetry)
- **`pytest.ini`** : Pytest configuration file

---

# Dataset 📚

## About the database

| **Variables** | **Full name** | **Frequency** | **Dtype** | **Unit/Nature** |
| ------ | ------ | ------ | ------ | ------ |
| **DEXUSEU** | EUR/USD Exchange Rate | Exchange rate between the U.S. dollar and the euro | Daily | Numeric (float) | Rate (value of 1 EUR in USD) |
| **FEDFUNDS** | Federal Funds Rate | Monthly | Numeric (float) | Percentage (%) |
| **CPIAUCSL** | Consumer Price Index (US) | Monthly | Numeric (float) | Index (base 100) |
| **irt_lt_mcby_m** | Euro Area Long-Term Government Bond Yields | Monthly | Numeric (float) | Percentage (%) |
| **tps0023** |	Euro Area Unemployment Rate	| Monthly | Numeric (float)	| Percentage (%) |


---

# 🤝 Authors and acknowledgment

The application was developed by students of the Master's program in « Statistique pour l’Évaluation et la Prévision » at the University of Reims Champagne-Ardenne, Class of 2025–2026. Below are the contributors and their respective roles :  
- **MADOU GAGI GREMA Ismael** (M2 APE)  : Data Engineer
- **MAHAMAN LAWAL Rilwanou** (M2 APE) : Data Scientist
- **MOUILLET Antonin** (M2 APE) : Data Analyst
- **NGUYEN Trong-Khanh** (M2 MA) : Product Owner / Data Governance
- **POTIER Enzo** (M2 MA) : FrontEnd/User Interface
