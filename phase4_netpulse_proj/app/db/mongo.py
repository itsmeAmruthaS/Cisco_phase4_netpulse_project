from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from app.config import (
    ALERTS_COLLECTION,
    DEVICES_COLLECTION,
    MONGODB_DB_NAME,
    MONGODB_URI,
)


def create_mongo_client() -> MongoClient:
    return MongoClient(MONGODB_URI)


def get_db(client: MongoClient) -> Database:
    return client[MONGODB_DB_NAME]


def get_devices_collection(db: Database) -> Collection:
    return db[DEVICES_COLLECTION]


def get_alerts_collection(db: Database) -> Collection:
    return db[ALERTS_COLLECTION]
