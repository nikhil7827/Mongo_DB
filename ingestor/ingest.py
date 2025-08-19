import os
import time
import random
import signal
import sys
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient, errors

MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "iot_db")
COLL_NAME = os.getenv("COLLECTION_NAME", "temperature_ts")

running = True

def handle_sigterm(signum, frame):
    global running
    running = False

signal.signal(signal.SIGTERM, handle_sigterm)
signal.signal(signal.SIGINT, handle_sigterm)

def ensure_timeseries_collection(db, name):
    # Create a time-series collection if it doesn't exist
    if name not in db.list_collection_names():
        db.create_collection(
            name,
            timeseries={
                "timeField": "timestamp",
                "metaField": "sensor_id",
                "granularity": "seconds"
            }
        )
        # Helpful index for querying by sensor or time
        db[name].create_index("sensor_id")
        db[name].create_index("timestamp")

def main():
    client = MongoClient(MONGO_URL)
    db = client[DB_NAME]
    ensure_timeseries_collection(db, COLL_NAME)
    coll = db[COLL_NAME]

    sensors = ["sensor_1", "sensor_2", "sensor_3"]
    base = 22.0  # base temp °C

    print("Ingestor started. Writing data every second...")
    while running:
        now = datetime.now(timezone.utc)
        for s in sensors:
            noise = random.uniform(-0.6, 0.6)
            drift = 0.05 * (hash(s) % 5)  # tiny per-sensor drift
            doc = {
                "timestamp": now,
                "sensor_id": s,
                "temperature": round(base + drift + noise, 2)
            }
            try:
                coll.insert_one(doc)
            except errors.PyMongoError as e:
                print("Mongo insert error:", e, file=sys.stderr)
        time.sleep(1)

    print("Ingestor stopping.")

if __name__ == "__main__":
    main()
