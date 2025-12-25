import os
import logging
from pathlib import Path
from dotenv import load_dotenv
import psycopg2

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

if not logger.hasHandlers():
    handler = logging.StreamHandler()
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)


TABLE_NAME = "forex_data" 
BASE_DIR = Path(__file__).resolve().parents[3]
csv_path = BASE_DIR / "data" / "processed" / "data_for_model.csv"

load_dotenv()

con = psycopg2.connect(
    host=os.getenv("POSTGRES_HOST"),
    port=os.getenv("POSTGRES_PORT"),
    dbname=os.getenv("POSTGRES_DB"),
    user=os.getenv("POSTGRES_USER"),
    password=os.getenv("POSTGRES_PASSWORD"),)

logger.info("PostgreSQL connection established")

with con, con.cursor() as cur:
    logger.info("Truncating table %s", TABLE_NAME)
    cur.execute(f"TRUNCATE TABLE public.{TABLE_NAME};")

    logger.info("Importing CSV file → %s", csv_path)

    with open(csv_path, "r", encoding="utf-8") as f:
        cur.copy_expert(
            f"COPY public.{TABLE_NAME} FROM STDIN WITH CSV HEADER DELIMITER ','",
            f)

logger.info("✔ Table %s successfully updated from CSV", TABLE_NAME)


