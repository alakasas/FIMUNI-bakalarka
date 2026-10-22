import ast
import re
from pathlib import Path
import json



xml_path = Path(__file__).resolve().parent.parent / "predmety.xml"



with open(xml_path, encoding="utf-8") as f:
    text = f.read()

text = text.replace("<*>", "")


 
text = re.sub(pattern=r"<.*?>", repl="", string=text) # remove <BR> and other <ANYTHING>
text = re.sub(pattern=r",\s*}", repl="}", string=text) # remove , at the end for json compatibility

json.load(text)



