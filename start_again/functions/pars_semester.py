from typing import List, Tuple

def pars_semester(text: str) -> Tuple[List[str], List[str]]:

    if len(text) == 1:
        return [str(text)], [None]

    if ":" not in text:

        part1, part2 = text.split("/")

        list1 = [str(x) for x in part1.split(",")]
        list2 = [str(x) for x in part2.split(",")]

        return list1, list2
    
    if ":" in text:
        x = text.split(" ")
