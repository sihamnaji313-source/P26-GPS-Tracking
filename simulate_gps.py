import csv
import requests
from pathlib import Path

API_URL = "http://127.0.0.1:8000/api/positions"
CSV_FILE = Path(__file__).parent / "dataset" / "positions.csv"

def simulate():
    if not CSV_FILE.exists():
        print(f"Fichier introuvable : {CSV_FILE}")
        return

    success = 0
    errors = 0

    with open(CSV_FILE, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            position = {
                "vehicle_id": row["vehicle_id"],
                "recorded_at": row["recorded_at"],
                "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"]),
                "speed": float(row["speed"]),
                "is_moving": row["is_moving"].strip().lower() == "true"
            }

            try:
                response = requests.post(
                    API_URL,
                    json=position,
                    timeout=10
                )

                response.raise_for_status()
                success += 1

            except requests.RequestException as error:
                errors += 1
                print(f"Erreur {position['vehicle_id']}: {error}")

            if (success + errors) % 500 == 0:
                print(f"{success + errors}/10000 positions traitées")

    print("\nSIMULATION TERMINÉE")
    print(f"Positions envoyées avec succès : {success}")
    print(f"Erreurs : {errors}")

if __name__ == "__main__":
    simulate()
