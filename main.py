
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from cassandra.cluster import Cluster
from datetime import date, datetime, timedelta, timezone
from pydantic import BaseModel, Field

app = FastAPI(
    title="P26 - GPS Tracking",
    description="Vehicle tracking and route analysis",
    version="2.1.0"
)

# CONNEXION CASSANDRA
cluster = Cluster(["127.0.0.1"])
session = cluster.connect("gps_tracking")

# FRONTEND
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


# GPS POSITION MODEL
class GPSPosition(BaseModel):
    vehicle_id: str
    recorded_at: datetime
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    speed: float = Field(ge=0)
    is_moving: bool


# HOME PAGE
@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


# VEHICLES
def get_vehicles():
    rows = session.execute(
        "SELECT vehicle_id, vehicle_name FROM vehicles"
    )

    return sorted(
        [
            {
                "vehicle_id": row.vehicle_id,
                "vehicle_name": row.vehicle_name or row.vehicle_id
            }
            for row in rows
        ],
        key=lambda v: v["vehicle_id"]
    )


def get_vehicle_ids():
    return [v["vehicle_id"] for v in get_vehicles()]


def get_vehicle_name(vehicle_id):
    for vehicle in get_vehicles():
        if vehicle["vehicle_id"] == vehicle_id:
            return vehicle["vehicle_name"]
    return vehicle_id


# GPS POSITIONS
def get_positions(vehicle_id: str, period: date):
    query = """
        SELECT recorded_at, latitude, longitude, speed, is_moving
        FROM positions_by_vehicle_day_new
        WHERE vehicle_id = %s AND period = %s
    """

    return list(session.execute(query, (vehicle_id, period)))


# API: GPS INGESTION
@app.post("/api/positions", status_code=201)
def ingest_position(position: GPSPosition):

    vehicle = session.execute(
        "SELECT vehicle_id FROM vehicles WHERE vehicle_id = %s",
        (position.vehicle_id,)
    ).one()

    if vehicle is None:
        raise HTTPException(
            status_code=404,
            detail="Véhicule introuvable"
        )

    # Convert timestamp to UTC before storing it.
    recorded_at = position.recorded_at

    if recorded_at.tzinfo is not None:
        recorded_at = recorded_at.astimezone(
            timezone.utc
        ).replace(tzinfo=None)

    period = recorded_at.date()

    query = """
        INSERT INTO positions_by_vehicle_day_new (
            vehicle_id,
            period,
            recorded_at,
            is_moving,
            latitude,
            longitude,
            speed
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """

    try:
        session.execute(
            query,
            (
                position.vehicle_id,
                period,
                recorded_at,
                position.is_moving,
                position.latitude,
                position.longitude,
                position.speed
            )
        )
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur Cassandra: {str(error)}"
        )

    return {
        "message": "Position GPS enregistrée avec succès",
        "vehicle_id": position.vehicle_id,
        "period": str(period),
        "recorded_at": recorded_at.isoformat()
    }


# STOP DETECTION
def detect_stops(period: date, threshold_minutes: int = 15):
    stops = []

    for vehicle_id in get_vehicle_ids():
        rows = get_positions(vehicle_id, period)
        stopped_positions = []

        def save_stop(positions):
            if not positions:
                return

            start = positions[0].recorded_at
            end = positions[-1].recorded_at

            # Each GPS position represents a 5-minute interval.
            duration = int(
                (end - start).total_seconds() / 60
            ) + 5

            if duration >= threshold_minutes:
                stops.append({
                    "vehicle_id": vehicle_id,
                    "vehicle_name": get_vehicle_name(vehicle_id),
                    "start": start.isoformat(),
                    "end": end.isoformat(),
                    "duration_minutes": duration,
                    "latitude": positions[0].latitude,
                    "longitude": positions[0].longitude
                })

        for row in rows:
            is_stopped = (
                row.is_moving is False and row.speed <= 0
            )

            if is_stopped:
                if stopped_positions:
                    previous = stopped_positions[-1].recorded_at
                    difference = row.recorded_at - previous

                    if difference > timedelta(minutes=5):
                        save_stop(stopped_positions)
                        stopped_positions = []

                stopped_positions.append(row)

            else:
                save_stop(stopped_positions)
                stopped_positions = []

        save_stop(stopped_positions)

    return stops


# API: VEHICLES
@app.get("/api/vehicles")
def vehicles_endpoint():
    vehicles = get_vehicles()

    return {
        "total_vehicles": len(vehicles),
        "vehicles": vehicles
    }


# API: GPS POSITIONS
@app.get("/api/vehicles/{vehicle_id}/positions")
def positions_endpoint(vehicle_id: str, period: date):
    if vehicle_id not in get_vehicle_ids():
        raise HTTPException(404, "Véhicule introuvable")

    rows = get_positions(vehicle_id, period)

    positions = [
        {
            "recorded_at": row.recorded_at.isoformat(),
            "latitude": row.latitude,
            "longitude": row.longitude,
            "speed": row.speed,
            "is_moving": row.is_moving
        }
        for row in rows
    ]

    if not positions:
        raise HTTPException(404, "Aucune position trouvée")

    return {
        "vehicle_id": vehicle_id,
        "vehicle_name": get_vehicle_name(vehicle_id),
        "period": str(period),
        "total_positions": len(positions),
        "positions": positions
    }


# API: PROLONGED STOPS
@app.get("/api/stops")
def stops_endpoint(
    period: date,
    threshold_minutes: int = 15
):
    if threshold_minutes < 1:
        raise HTTPException(400, "Seuil invalide")

    stops = detect_stops(period, threshold_minutes)

    return {
        "period": str(period),
        "threshold_minutes": threshold_minutes,
        "total_stops": len(stops),
        "stops": stops
    }


# API: STATISTICS
@app.get("/api/stats")
def stats_endpoint(period: date):
    vehicles = get_vehicles()

    total_positions = 0
    active_vehicles = 0

    for vehicle in vehicles:
        vehicle_id = vehicle["vehicle_id"]
        rows = get_positions(vehicle_id, period)

        total_positions += len(rows)

        if any(row.is_moving for row in rows):
            active_vehicles += 1

    stops = detect_stops(period, 15)

    return {
        "total_vehicles": len(vehicles),
        "total_positions": total_positions,
        "active_vehicles": active_vehicles,
        "total_stops": len(stops)
    }
