import socket
import threading
import time
import psycopg2
import psycopg2.extras
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import defaultdict

# NeonDB connection settings
DB_HOST = '[hostinfo]'
DB_PORT = 5432
DB_NAME = '[dbname]'
DB_USER = '[username]'
DB_PASS = '[dbpassword]'  

def connect_db():
    """Connect to NeonDB/Postgres with a dict‐style cursor."""
    conn = psycopg2.connect(
        host     = DB_HOST,
        port     = DB_PORT,
        dbname   = DB_NAME,
        user     = DB_USER,
        password = DB_PASS,
        sslmode  = 'require'
    )
    conn.autocommit = True
    return conn

# Create the reading tables 
def create_reading_tables(cur):
    cur.execute("""
    CREATE TABLE IF NOT EXISTS fridge_readings (
      readingId              BIGSERIAL PRIMARY KEY,
      metadataId             INTEGER NOT NULL REFERENCES smart_devices_metadata(id),
      timestamp              TIMESTAMPTZ,
      ammeterReadings        REAL,
      moistureReadings       REAL,
      thermistorReadings     REAL
    );
    CREATE TABLE IF NOT EXISTS dishwasher_readings (
      readingId                  BIGSERIAL PRIMARY KEY,
      metadataId                 INTEGER NOT NULL REFERENCES smart_devices_metadata(id),
      timestamp                  TIMESTAMPTZ,
      ammeterReadings            REAL,
      waterConsumptionReadings   REAL
    );
    CREATE TABLE IF NOT EXISTS last_processed_payload (
      id                SERIAL PRIMARY KEY,
      last_processed    BIGINT NOT NULL
    );
    """)
    # make sure we have one row to track progress
    cur.execute("SELECT COUNT(*) FROM last_processed_payload;")
    if cur.fetchone()['count'] == 0:
        cur.execute("INSERT INTO last_processed_payload (last_processed) VALUES (0);")

# Background ETL of JSON → relational
def process_payload(cur, stop_event):
    """
    Poll smart_devices_virtual for new rows, parse each payload,
    and insert into the appropriate readings table.
    """
    while not stop_event.is_set():
        # get last_processed
        cur.execute("SELECT last_processed FROM last_processed_payload;")
        last_id = cur.fetchone()['last_processed']

        #  fetch new payloads
        cur.execute("""
          SELECT id, payload, time AT TIME ZONE 'UTC' AS ts
          FROM smart_devices_virtual
          WHERE id > %s
          ORDER BY id;
        """, (last_id,))
        rows = cur.fetchall()

        if not rows:
            time.sleep(5)
            continue

        for row in rows:
            pid  = row['id']
            p    = row['payload']
            ts   = row['ts']
            
            # update cursor immediately so restarts don’t reprocess
            cur.execute("UPDATE last_processed_payload SET last_processed = %s;", (pid,))

            # find metadataId for this asset_uid
            uid = p.get('parent_asset_uid')
            cur.execute("SELECT id FROM smart_devices_metadata WHERE \"assetUid\" = %s", (uid,))
            m = cur.fetchone()
            if not m:
                continue
            mid = m['id']

            # decide fridge vs dishwasher by presence of keys
            if any('moisture' in k.lower() for k in p):
                # fridge: expects keys: Fridge_Ammeter, Moisture Meter - Moisture meter, Fridge_Thermistor
                am  = float(p.get('Fridge_Ammeter', 0.0))
                mo  = float(p.get('Moisture Meter - Moisture meter', 0.0))
                th  = float(p.get('Fridge_Thermistor', 0.0))
                cur.execute("""
                  INSERT INTO fridge_readings
                    (metadataId, timestamp, ammeterReadings, moistureReadings, thermistorReadings)
                  VALUES (%s,%s,%s,%s,%s);
                """, (mid, ts, am, mo, th))

            elif any('water' in k.lower() for k in p):
                # dishwasher: expects keys: CurrentSensor-Ammeter, WaterSensor-WaterUsage
                am  = float(p.get('CurrentSensor-Ammeter', 0.0))
                wc  = float(p.get('WaterSensor-WaterUsage', 0.0))
                cur.execute("""
                  INSERT INTO dishwasher_readings
                    (metadataId, timestamp, ammeterReadings, waterConsumptionReadings)
                  VALUES (%s,%s,%s,%s);
                """, (mid, ts, am, wc))

        # loop immediately to catch up without delay

# Time helper
def now_pst():
    return datetime.now(ZoneInfo('America/Los_Angeles'))

# Query handlers on the new tables
def process_fridge(cur):
    cur.execute("""
      SELECT AVG(moistureReadings) AS avg_rh
      FROM fridge_readings
      WHERE timestamp >= NOW() - INTERVAL '3 hours';
    """)
    r = cur.fetchone()
    if not r or r['avg_rh'] is None:
        return "No fridge data for the past 3 hours."
    return (f"As of {now_pst():%Y-%m-%d %H:%M %Z}, "
            f"average fridge humidity (3h) is {r['avg_rh']:.1f}% RH.")

def process_dishwasher(cur):
    cur.execute("""
      SELECT AVG(waterConsumptionReadings) AS avg_l
      FROM dishwasher_readings;
    """)
    r = cur.fetchone()
    if not r or r['avg_l'] is None:
        return "No dishwasher data."
    gal = r['avg_l'] * 0.264172
    return (f"As of {now_pst():%Y-%m-%d %H:%M %Z}, "
            f"average dishwasher water per cycle is {gal:.2f} gal.")

def process_electricity(cur):
    cur.execute("""
      SELECT metadataId,
             SUM(ammeterReadings)/1000.0 AS kwh
      FROM (
        SELECT metadataId, ammeterReadings FROM fridge_readings
        UNION ALL
        SELECT metadataId, ammeterReadings FROM dishwasher_readings
      ) t
      GROUP BY metadataId
      ORDER BY kwh DESC
      LIMIT 1;
    """)
    r = cur.fetchone()
    if not r:
        return "No electricity data."
    return (f"As of {now_pst():%Y-%m-%d %H:%M %Z}, "
            f"device {r['metadataid']} consumed the most electricity: {r['kwh']:.2f} kWh.")

# Main TCP server loop
def start_server(host='', port=2345):
    conn      = connect_db()
    main_cur  = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    etl_cur   = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    # create tables + last-processed row
    create_reading_tables(etl_cur)

    # start background thread to ETL JSON → relational
    stop_event = threading.Event()
    t = threading.Thread(target=process_payload, args=(etl_cur, stop_event), daemon=True)
    t.start()

    # start listening for client queries
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind((host, port))
    sock.listen(1)
    print(f"Server listening on port {port}…")

    client, addr = sock.accept()
    print("Connection from", addr)
    try:
        while True:
            data = client.recv(4096)
            if not data:
                break
            q = data.decode().strip().lower()

            if "average moisture" in q:
                resp = process_fridge(main_cur)
            elif "average water consumption" in q:
                resp = process_dishwasher(main_cur)
            elif "which device consumed more electricity" in q:
                resp = process_electricity(main_cur)
            else:
                resp = (
                  "Sorry, please use exactly one of:\n"
                  " • What is the average moisture inside my kitchen fridge in the past three hours?\n"
                  " • What is the average water consumption per cycle in my smart dishwasher?\n"
                  " • Which device consumed more electricity among my three IoT devices?"
                )
            client.send(resp.encode())
    finally:
        stop_event.set()
        client.close()
        sock.close()
        conn.close()

if __name__ == "__main__":
    p = input("Port (default 1024): ")
    try:    port = int(p) if p else 1024
    except: port = 1024
    start_server(port=port)

