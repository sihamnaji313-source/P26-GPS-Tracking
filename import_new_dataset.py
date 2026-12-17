import csv
from collections import Counter
from datetime import date, datetime, timezone
from cassandra.cluster import Cluster
from cassandra.query import SimpleStatement

CSV_FILE = "dataset/positions.csv"
TABLE = "positions_by_vehicle_day_new"

# 1. Lire et vérifier le CSV
with open(CSV_FILE, newline="", encoding="utf-8") as file:
    rows = list(csv.DictReader(file))

counts = Counter(row["vehicle_id"] for row in rows)

print("Total positions :", len(rows))
print("Nombre de véhicules :", len(counts))

if len(rows) != 10000:
    raise SystemExit("ERREUR : le CSV doit contenir exactement 10000 positions.")

if len(counts) != 20 or any(n != 500 for n in counts.values()):
    raise SystemExit("ERREUR : chaque véhicule doit avoir exactement 500 positions.")

# 2. Connexion Cassandra
cluster = Cluster(["127.0.0.1"])
session = cluster.connect("gps_tracking")

try:
    existing = session.execute(
        f"SELECT COUNT(*) FROM {TABLE}"
    ).one().count

    if existing != 0:
        raise SystemExit(
            f"ERREUR : {TABLE} contient déjà {existing} lignes. Import annulé."
        )

    # 3. Préparer l'insertion
    insert = session.prepare(f"""
        INSERT INTO {TABLE}
        (vehicle_id, period, recorded_at, is_moving,
         latitude, longitude, speed)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """)

    # 4. Importer les données
    for index, row in enumerate(rows, start=1):
        recorded_at = datetime.fromisoformat(
            row["recorded_at"].replace("Z", "+00:00")
        ).astimezone(timezone.utc).replace(tzinfo=None)

        session.execute(insert, (
            row["vehicle_id"],
            date.fromisoformat(row["period"]),
            recorded_at,
            row["is_moving"].strip().lower() == "true",
            float(row["latitude"]),
            float(row["longitude"]),
            float(row["speed"]),
        ))

        if index % 1000 == 0:
            print(f"{index}/10000 positions importées")

    print("IMPORT TERMINÉ AVEC SUCCÈS !")

finally:
    cluster.shutdown()
