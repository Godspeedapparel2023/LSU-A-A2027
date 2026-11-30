import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "instance" / "aa2027.db"

connection = sqlite3.connect(DB_PATH)
connection.row_factory = sqlite3.Row

print("=" * 75)
print("A&A 2027 - COMPLETE DATABASE SCHEMA")
print("=" * 75)

tables = connection.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
      AND name NOT LIKE 'sqlite_%'
    ORDER BY name
""").fetchall()

for item in tables:
    table = item["name"]

    print("\n" + "=" * 75)
    print(f"TABLE: {table}")
    print("=" * 75)

    columns = connection.execute(
        f'PRAGMA table_info("{table}")'
    ).fetchall()

    print("\nCOLUMNS:")
    for column in columns:
        print(
            f"  {column['name']} | "
            f"TYPE: {column['type']} | "
            f"NOT NULL: {column['notnull']} | "
            f"DEFAULT: {column['dflt_value']} | "
            f"PRIMARY KEY: {column['pk']}"
        )

    foreign_keys = connection.execute(
        f'PRAGMA foreign_key_list("{table}")'
    ).fetchall()

    print("\nFOREIGN KEYS:")
    if foreign_keys:
        for fk in foreign_keys:
            print(
                f"  {fk['from']} -> "
                f"{fk['table']}.{fk['to']}"
            )
    else:
        print("  None")

    indexes = connection.execute(
        f'PRAGMA index_list("{table}")'
    ).fetchall()

    print("\nINDEXES:")
    if indexes:
        for index in indexes:
            print(f"  {index['name']} | UNIQUE: {index['unique']}")
    else:
        print("  None")

print("\n" + "=" * 75)
print("END OF DATABASE SCHEMA")
print("=" * 75)

connection.close()