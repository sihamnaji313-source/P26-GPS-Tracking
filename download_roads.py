
import osmnx as ox
from pathlib import Path

# Configuration
PLACE = "Casablanca, Morocco"
OUTPUT_DIR = Path("data")
OUTPUT_FILE = OUTPUT_DIR / "casablanca_roads.graphml"

def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    ox.settings.use_cache = True
    ox.settings.log_console = True
    ox.settings.timeout = 300

    print("Downloading Casablanca road network...")

    graph = ox.graph_from_place(
        PLACE,
        network_type="drive",
        simplify=True
    )

    print("\nRoad network downloaded successfully!")
    print(f"Nodes: {len(graph.nodes):,}")
    print(f"Edges: {len(graph.edges):,}")

    ox.save_graphml(graph, OUTPUT_FILE)

    print(f"\nSaved to: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
