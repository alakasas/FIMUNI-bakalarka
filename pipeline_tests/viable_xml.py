from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from functions.kontroly import kontrola_xml

errors = kontrola_xml()

if len(errors) > 0:
    print("\n".join(errors))
    sys.exit(1)
