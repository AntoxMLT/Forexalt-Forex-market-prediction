# **ForeXalt**





# 🚀 Run the Project with Docker (SIMPLE GUIDE)

## Prerequisites
- **Docker Desktop** installed and running or
- **Docker engine in WSL Ubuntu**

---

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

# 🤝 Authors and acknowledgment

The application was developed by students of the Master's program in « Statistique pour l’Évaluation et la Prévision » at the University of Reims Champagne-Ardenne, Class of 2025–2026. Below are the contributors and their respective roles :  
- **MADOU GAGI GREMA Ismael** (M2 APE)  : Data Ingineer
- **MAHAMAN LAWAL Rilwanou** (M2 APE) : Data Scientist
- **MOUILLET Antonin** (M2 APE) : Data Analyst
- **NGUYEN Trong-Khanh** (M2 MA) : Product Owner / Data Governance
- **POTIER Enzo** (M2 MA) : FrontEnd/User Interface
