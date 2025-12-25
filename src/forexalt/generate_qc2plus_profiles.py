from pathlib import Path
import os
import logging
from dotenv import load_dotenv
logging.basicConfig(level=logging.INFO)
load_dotenv()

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent
template_path = PROJECT_ROOT / "profiles.template.yml"
output_path = PROJECT_ROOT / "profiles.yml"  

raw_text = template_path.read_text(encoding="utf-8")

expanded_text = os.path.expandvars(raw_text)
output_path.write_text(expanded_text, encoding="utf-8")

logger.info(f"✅ Fichier généré : {output_path}")
