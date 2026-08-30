from typing import List, Tuple

def pars_semester(text: str) -> Tuple[List[str], List[str]]:


    list1 = []
    list2 = []

    if "/" not in text:
        for num in text.split(","):
            list1.append(str(num))
            list2.append(None)
        return list1, list2

    part1, part2 = text.split("/")

    list1 = [str(x) for x in part1.split(",")]
    list2 = [str(x) for x in part2.split(",")]

    return list1, list2

