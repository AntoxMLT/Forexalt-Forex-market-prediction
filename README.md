# **ForeXalt**


## Project goals 🎯

Predicting exchange rates using fundamental economic data.
Providing users with a quantitative tool based on fundamental analysis, as an alternative to technical (chartist) analysis.
Offering a data-driven framework for managing currency risk based on the model's forecasts.

---


# Installation

## Method 1 : with Docker Desktop

1. Install **Docker Desktop**: From [www.docker.com](https://www.docker.com/products/docker-desktop/)
   Start Docker Desktop.

If you are on Windows, install and link **WSL (Ubuntu)**:

```Type
wsl --install -d Ubuntu
```

Then open **Docker Desktop → Settings → Resources → WSL Integration**
✅ Enable **Ubuntu**, then click **Apply & Restart**.

2. Clone the Git repository to your local machine and move there:

```bash
git clone https://gitlab-mi.univ-reims.fr/nguy0127/forexalt.git
cd forexalt
```

Switch to Ubuntu
```
wsl 
```
Launch our app
```
sudo docker compose up
```

> This command builds the image, installs dependencies via **Poetry**,
> and automatically runs your main script (`src/main.py`).

To stop the app:

```bash
sudo docker compose down
```


## Method 2 : by installing Python and Poetry manually

1. Install **Python 3.11+**: From [Python.org](https://www.python.org/).

2. Install **Poetry**: From [https://python-poetry.org](https://python-poetry.org/docs/#installation).


3. Clone the Git repository to your local machine and move there:

```bash
git clone https://gitlab-mi.univ-reims.fr/nguy0127/forexalt.git
cd forexalt
```

4. Run our app (caution: first run installs dependencies and can take a while):

```bash
poetry install
poetry run python -m src.main
```

---


# The repository is structured as follows : 

- **`data/`** 📂
    - Contains the datasets used for the project.
        - **'processed/'** 📂 : cleaned and harmonized datasets ready for modeling    
        - **'raw/'** 📂 : Original datasets dowloaded from FRED ans Eurostat API
- **`documents/`** 📂
    - Includes documentation related to the project.
        - `forexalt_customer_presentation_sprint_1.pptx` : Presentation slides for the first sprint review
        - `logigramme_forexalt.png` : Diagram illustrating the interface logic
        - `report_forexalt.pdf` : Documentation detailing our product
        - `roadmap_forexalt.pdf` : The planning of this project
- **`src/`** 📂
    - Contains Python scripts for ForeXalt project.
        - **`analysis/`** 📂 : Scripts for exploratory data analysis and visualization
        - **`data_ingestion/`** 📂 : Scripts for API calls, data extraction and storage
        - **`interface/`** 📂 : Dashboard and visualisation layer for end users
        - **`models/`** 📂 : Machine leaning models and prideiction logic
        - **`preprocessing/`** 📂 : Data cleaning, transformation and feature engineering
        - `main.py` : Main entry to run the app
- **`tests/`** 📂 
    - Contains unit tests to ensure code reliability and robustness.
        - **`analysis/`** 📂 : Tests for data exploration, visualization, and statistical analysis functions
        - **`data_ingestion/`** 📂 : Tests for data collection and API connection
        - **`interface/`** 📂 : Tests for user interface components and dashboard rendering 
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
| **DEXUSEU** | EUR/USD Exchange Rate | Daily | Numeric (float) | Rate (value of 1 EUR in USD) |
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
- **POTIER Enzo** (M2 MA) : FrontEnd/ User Interface
