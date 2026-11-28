"""MongoDB Atlas connection, collections, validators and indexes."""
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import PyMongoError, CollectionInvalid
import config

_client = None

TXN_TYPES = ["cash_sale", "upi_sale", "credit_sale", "expense", "purchase", "credit_repayment"]

TXN_VALIDATOR = {"$jsonSchema": {
    "bsonType": "object",
    "required": ["transaction_id", "vendor_id", "transaction_type", "amount_paise",
                 "amount_received_paise", "payment_method", "date", "created_at", "status"],
    "properties": {
        "transaction_type": {"enum": TXN_TYPES},
        "amount_paise": {"bsonType": ["int", "long"], "minimum": 1},
        "amount_received_paise": {"bsonType": ["int", "long"], "minimum": 0},
        "payment_method": {"enum": ["cash", "upi", "credit"]},
        "status": {"enum": ["confirmed", "reversed"]},
    },
}}


def get_client():
    global _client
    if _client is None:
        if config.is_placeholder(config.MONGO_URI):
            raise RuntimeError("MONGO_URI is not set in .env")
        _client = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=6000, tz_aware=True)
    return _client


def get_db():
    return get_client()[config.MONGO_DB_NAME]


def test_connection():
    """Returns (ok, message). Never raises and never leaks the connection string."""
    try:
        get_client().admin.command("ping")
        return True, "Connected to MongoDB Atlas"
    except RuntimeError as e:
        return False, str(e)
    except PyMongoError:
        return False, ("Could not connect to MongoDB. Check MONGO_URI, the database user's password "
                       "and Atlas > Network Access (allow your IP address).")


def init_indexes():
    """Create validators and indexes. Safe to run on every start."""
    db = get_db()
    try:
        try:
            db.create_collection("transactions", validator=TXN_VALIDATOR)
        except CollectionInvalid:
            db.command("collMod", "transactions", validator=TXN_VALIDATOR)
    except PyMongoError as e:  # e.g. limited Atlas permissions: continue without the validator
        print("[WARN] Could not apply transaction validator:", type(e).__name__)

    db.vendors.create_index([("mobile", ASCENDING)], unique=True)
    db.vendors.create_index([("name_key", ASCENDING)])
    db.customers.create_index([("vendor_id", ASCENDING), ("name_key", ASCENDING)], unique=True)
    db.transactions.create_index([("transaction_id", ASCENDING)], unique=True)
    db.transactions.create_index([("vendor_id", ASCENDING), ("date", DESCENDING)])
    db.transactions.create_index([("vendor_id", ASCENDING), ("customer_id", ASCENDING)])
    db.transactions.create_index([("idempotency_key", ASCENDING)], unique=True,
                                 partialFilterExpression={"idempotency_key": {"$type": "string"}})
    db.receipts.create_index([("receipt_id", ASCENDING)], unique=True)
    db.receipts.create_index([("vendor_id", ASCENDING), ("transaction_id", ASCENDING)])
    db.audit_logs.create_index([("vendor_id", ASCENDING), ("created_at", DESCENDING)])
    db.drafts.create_index([("draft_id", ASCENDING)], unique=True)
    db.drafts.create_index([("created_at", ASCENDING)], expireAfterSeconds=900)  # drafts expire in 15 min
    db.counters.create_index([("vendor_id", ASCENDING), ("fy", ASCENDING)], unique=True)
