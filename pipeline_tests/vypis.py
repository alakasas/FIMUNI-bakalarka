"""Spolocny vypis chyb pre skripty CI: chyby medzi ciarami, aby sa dali v logu jobu lahko najst."""
import sys

CIARA = "-" * 60


def chyby_a_koniec(text: str):
    """Vypise `text` medzi ciarami a skonci s chybou (job v pipeline zlyha)."""
    print(f"{CIARA}\n\n{text}\n\n{CIARA}")
    sys.exit(1)


def only_warning(riadky: list[str]):
    """Vypise zistenia poloziek s `only_warning: true`; job kvoli nim nezlyha."""
    if riadky:
        print(f"{CIARA}\n\nWARNING (only_warning, pipeline nezhodia):\n\n" + "\n\n".join(riadky) + f"\n\n{CIARA}\n")
