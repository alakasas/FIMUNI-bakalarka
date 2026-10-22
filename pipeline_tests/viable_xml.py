from pathlib import Path
import re
import json

xml_path = Path(__file__).resolve().parent.parent / "subjects" / "predmety.xml"

with open(xml_path, encoding="utf-8") as f:
    text = f.read()
 
text = re.sub(pattern=r"<.*?>", repl="", string=text) # remove <BR> and other <ANYTHING>
text = re.sub(pattern=r",\s*}", repl="}", string=text) # remove , at the end for json compatibility

json.loads(text)