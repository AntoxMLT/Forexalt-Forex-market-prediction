# **ForeXalt**

This application is strictly for **educational** and **research** purposes.
It **does not** constitute financial advice. Do **not** use it to make investment decisions.
Past performance is not indicative of future results.

## Project goals 🎯

Predicting exchange rates using fundamental economic data.
Providing users with a quantitative tool based on fundamental analysis, as an alternative to technical (chartist) analysis.
Offering a data-driven framework for managing currency risk based on the model's forecasts.

---


# Installation

## Method 1 : with Docker Desktop

1. Install **Docker Desktop**: From [www.docker.com](https://www.docker.com/products/docker-desktop/)
   Start Docker Desktop.

2. Clone the Git repository to your local machine and move there:

```bash
git clone https://gitlab-mi.univ-reims.fr/nguy0127/forexalt.git
cd forexalt
```

Launch our app
```
 docker compose -f .devcontainer/docker-compose.yaml up --build app
```

> This command builds the image, installs dependencies via **UV**,
> and automatically runs your main script (`src/forexalt/main.py`).

To stop the app:

```bash
docker compose down
```


## Method 2 : by installing Python and UV manually

1. Install **Python 3.13+**: From [Python.org](https://www.python.org/).

2. Install **UV**: From [https://docs.astral.sh/uv](https://docs.astral.sh/uv).

3. Clone the Git repository to your local machine and move there:

```bash
git clone https://gitlab-mi.univ-reims.fr/nguy0127/forexalt.git
cd forexalt
```

4. Run our app (caution: first run installs dependencies and can take a while):

```bash
uv sync
uv run streamlit run src/forexalt/main.py

```

---


# The repository is structured as follows : 

- **`.devcontainer/`** 📂
    - Development container configuration
- **`.streamlit/`** 📂
    - Contains configuration files for the Streamlit interface.
- **`data/`** 📂
    - Contains the datasets used for the ForeXalt project.
        - **`processed/`** 📂 : cleaned and harmonized datasets ready for modeling    
        - **`raw/`** 📂 : Original datasets dowloaded from FRED ans Eurostat APIs
- **`data_quality`** 📂 : Stores datasets and configs for PostgreSQL-based data-quality validation using 2CQP+
- **`documents/`** 📂
    - Includes documentation related to the project.
        - `forexalt_customer_presentation_sprint_1.pptx` : Presentation slides for the first sprint review
        - `forexalt_customer_presentation_sprint_2.pptx` : Presentation slides for the second sprint review
        - `forexalt_customer_presentation_sprint_3.pptx` : Presentation slides for the third sprint review
        - `forexalt_customer_presentation_sprint_4.pptx` : Presentation slides for the fourth sprint review
        - `logigramme_forexalt.png` : Diagram illustrating the interface logic
        - `report_forexalt.pdf` : Documentation detailing our product
        - `roadmap_forexalt.pdf` : The planning of this project
        - `variable_glossary.pdf` : Glossary describing all variables and their economic meaning
- **`src/`** 📂
    - Contains Python scripts for ForeXalt project.
        - **`forexalt/`** 📂
            - Main application package
                - **`analysis/`** 📂 : Scripts for exploratory data analysis and visualization
                - **`config/`** 📂 : Centralized configuration: paths, constants, global variables, environment overrides
                - **`data_ingestion/`** 📂 : Scripts for API calls, data extraction and storage
                - **`interface/`** 📂 : Dashboard and visualisation layer for end users
                - **`models/`** 📂 : Machine leaning models and pridiction logic
                - **`preprocessing/`** 📂 : Data cleaning, transformation and feature engineering
        - `__init__.py` : Package initializer
        - `main.py` : Application entrypoint used to launch the ForeXalt interface
- **`tests/`** 📂 
    - Contains unit tests to ensure code reliability and robustness.
        - **`test_analysis/`** 📂 : Tests for data exploration, visualization, and statistical analysis functions
        - **`test_data_ingestion/`** 📂 : Tests for data collection and API connection
        - **`test_interface/`** 📂 : Tests for user interface components and dashboard rendering 
        - **`test_models/`** 📂 : Tests for model training and evaluation
        - **`test_preprocessing/`** 📂 : Tests for data transformation functions
        - `conftest.py` : Shared pytest configurationand fixtures

- `.gitattributes` : Git configuration for consistent line endings and diffs
- `.gitignore` : Ignore temporary and environment-specific files
- `gitlab-ci.yml` : GitLab CI/CD configuration for automated testing and deployment
- `.pre-commit-config.yaml` : Pre-commit hooks: Ruff linting, formatting, whitespace cleanup, TOML checks
- `README.md` : A document describing the project's organization and usage
- `pyproject.toml` : Project configuration and dependency management (Poetry)
- `uv.lock` : Fully resolved dependency lockfile ensuring reproducible environments

---


# Dataset 📚

## About the database

The data used in the ForeXalt project come from two official sources: FRED (Federal Reserve Economic Data) and Eurostat.
FRED, maintained by the Federal Reserve Bank of St. Louis, provides reliable U.S. macroeconomic and financial time series such as interest rates, inflation, GDP, and employment.
Eurostat, the statistical office of the European Union, supplies comparable European indicators including inflation rates, unemployment, and production indexes.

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
