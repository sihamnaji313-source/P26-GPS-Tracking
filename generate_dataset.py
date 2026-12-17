
import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import osmnx as ox
import networkx as nx

# Configuration
N_VEHICLES = 20
DAYS = 7
POSITIONS_PER_VEHICLE = 500
INTERVAL_MINUTES = 5

RANDOM_SEED = 20261215
random.seed(RANDOM_SEED)

GRAPH_FILE = Path("data/casablanca_roads.graphml")
OUTPUT_DIR = Path("dataset")

# 500 positions distributed over 7 days = exactly 500 per vehicle
DAILY_COUNTS = [72, 72, 72, 72, 71, 71, 70]

def load_road_graph():
    if not GRAPH_FILE.exists():
        raise FileNotFoundError(f"Road graph not found: {GRAPH_FILE}")

    print("Loading Casablanca road network...")
    graph = ox.load_graphml(GRAPH_FILE)

    # Keep the largest connected road network
    undirected = graph.to_undirected()
    largest_component = max(
        nx.connected_components(undirected),
        key=len
    )
    graph = graph.subgraph(largest_component).copy()

    print("Road nodes:", len(graph.nodes))
    print("Road edges:", len(graph.edges))

    return graph


def make_route(graph, number_of_points):
    nodes = list(graph.nodes)

    # Find two connected points with a sufficiently long route
    for attempt in range(100):
        origin = random.choice(nodes)
        destination = random.choice(nodes)

        if origin == destination:
            continue

        try:
            route = nx.shortest_path(
                graph,
                origin,
                destination,
                weight="length"
            )
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            continue

        if len(route) >= 10:
            break
    else:
        raise RuntimeError("Could not find a suitable road route.")

    # Interpolate between consecutive connected road nodes
    route_points = []

    for i in range(number_of_points):
        position = i * (len(route) - 1) / max(1, number_of_points - 1)
        index = min(int(position), len(route) - 2)
        ratio = position - index

        node_a = graph.nodes[route[index]]
        node_b = graph.nodes[route[index + 1]]

        lat = node_a["y"] + (node_b["y"] - node_a["y"]) * ratio
        lon = node_a["x"] + (node_b["x"] - node_a["x"]) * ratio

        route_points.append((lat, lon))

    return route_points


def generate_vehicle(vehicle_id, first_day, graph, writer):
    total = 0

    for day_index in range(DAYS):
        current_date = first_day + timedelta(days=day_index)
        count = DAILY_COUNTS[day_index]

        route_points = make_route(graph, count)

        # One prolonged stop per day, lasting at least 20 minutes
        stop_start = random.randint(20, max(20, count - 7))
        stop_length = random.randint(4, 7)

        stop_position = route_points[stop_start]

        for step in range(count):
            timestamp = datetime.combine(
                current_date,
                datetime.min.time(),
                tzinfo=timezone.utc
            ) + timedelta(hours=7, minutes=step * INTERVAL_MINUTES)

            if stop_start <= step < stop_start + stop_length:
                latitude, longitude = stop_position
                speed = 0.0
                moving = False
            else:
                latitude, longitude = route_points[step]
                speed = round(random.uniform(20, 55), 2)
                moving = True

            writer.writerow([
                vehicle_id,
                current_date.isoformat(),
                timestamp.isoformat(),
                round(latitude, 7),
                round(longitude, 7),
                speed,
                str(moving).lower()
            ])

            total += 1

    return total


def main():
    if sum(DAILY_COUNTS) != POSITIONS_PER_VEHICLE:
        raise ValueError("Daily counts do not equal 500.")

    OUTPUT_DIR.mkdir(exist_ok=True)
    graph = load_road_graph()

    first_day = (
        datetime.now(timezone.utc).date()
        - timedelta(days=DAYS - 1)
    )

    total_positions = 0

    with open(OUTPUT_DIR / "vehicles.csv", "w", newline="") as vf, \
         open(OUTPUT_DIR / "positions.csv", "w", newline="") as pf:

        vehicle_writer = csv.writer(vf)
        position_writer = csv.writer(pf)

        vehicle_writer.writerow(["vehicle_id"])

        position_writer.writerow([
            "vehicle_id", "period", "recorded_at",
            "latitude", "longitude", "speed", "is_moving"
        ])

        for number in range(1, N_VEHICLES + 1):
            vehicle_id = f"VEHICLE_{number:02d}"
            vehicle_writer.writerow([vehicle_id])

            count = generate_vehicle(
                vehicle_id,
                first_day,
                graph,
                position_writer
            )

            total_positions += count
            print(f"{vehicle_id}: {count} positions generated")

    print("\nDataset generation completed!")
    print("Vehicles:", N_VEHICLES)
    print("Days:", DAYS)
    print("Positions per vehicle:", POSITIONS_PER_VEHICLE)
    print("Total positions:", total_positions)
    print("Files: dataset/vehicles.csv and dataset/positions.csv")


if __name__ == "__main__":
    main()

