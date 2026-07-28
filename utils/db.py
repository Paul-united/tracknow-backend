import os
from pymongo import MongoClient

_client = None
_db = None


def get_db():
    """
    Returns a singleton MongoDB database handle.
    Uses the 'gym_tracker' database inside your existing Atlas cluster.
    """
    global _client, _db
    if _db is None:
        mongo_uri = os.getenv("MONGO_URI")
        if not mongo_uri:
            raise RuntimeError("MONGO_URI environment variable is not set")
        _client = MongoClient(mongo_uri)
        _db = _client["gym_tracker"]
    return _db
