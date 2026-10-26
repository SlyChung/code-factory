"""Widgets: the toy factory's first component. Reads the catalog and answers questions about it."""
import csv
import os

CATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog.csv")


def load(path=CATALOG):
    """-> list of {"name", "colour", "grams"} rows, grams as int."""
    with open(path, newline="") as handle:
        return [dict(row, grams=int(row["grams"])) for row in csv.DictReader(handle)]


def heaviest(rows):
    return max(rows, key=lambda row: row["grams"])["name"] if rows else None


def by_colour(rows, colour):
    return [row["name"] for row in rows if row["colour"] == colour]
