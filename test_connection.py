
from cassandra.cluster import Cluster

try:
    cluster = Cluster(["127.0.0.1"])
    session = cluster.connect()

    print("Connexion Cassandra réussie !")

    session.set_keyspace("gps_tracking")

    rows = session.execute(
        "SELECT table_name FROM system_schema.tables "
        "WHERE keyspace_name = 'gps_tracking'"
    )

    print("\nTables disponibles :")
    for row in rows:
        print("-", row.table_name)

    cluster.shutdown()

except Exception as e:
    print("Erreur de connexion :", e)
