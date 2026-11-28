"""A tiny in-memory stand-in for the parts of PyMongo this project uses, so the test-suite runs without Atlas.
It is NOT a substitute for testing against real MongoDB (see README test checklist)."""
import copy
import os
import re
import sys
import types


def install_stubs_if_missing():
    try:
        import pymongo  # noqa: F401
        import bson     # noqa: F401
        return False
    except ImportError:
        pass

    class ObjectId:
        def __init__(self, v=None):
            self._v = str(v) if v is not None else os.urandom(12).hex()

        @classmethod
        def is_valid(cls, v):
            return isinstance(v, (str, cls)) and re.fullmatch(r"[0-9a-f]{24}", str(v)) is not None

        def __str__(self): return self._v
        __repr__ = __str__
        def __eq__(self, o): return isinstance(o, ObjectId) and o._v == self._v
        def __hash__(self): return hash(self._v)

    errors = types.ModuleType("pymongo.errors")

    class PyMongoError(Exception): pass
    class DuplicateKeyError(PyMongoError): pass
    class CollectionInvalid(PyMongoError): pass
    errors.PyMongoError, errors.DuplicateKeyError, errors.CollectionInvalid = PyMongoError, DuplicateKeyError, CollectionInvalid
    pm = types.ModuleType("pymongo")
    pm.MongoClient, pm.ASCENDING, pm.DESCENDING = object, 1, -1
    pm.ReturnDocument = type("ReturnDocument", (), {"BEFORE": False, "AFTER": True})
    pm.errors = errors
    bs = types.ModuleType("bson")
    bs.ObjectId = ObjectId
    sys.modules.update({"pymongo": pm, "pymongo.errors": errors, "bson": bs})
    return True


install_stubs_if_missing()
from bson import ObjectId                       # noqa: E402
from pymongo.errors import DuplicateKeyError    # noqa: E402


def _get(doc, key):
    return doc.get(key)


def _match(doc, flt):
    for k, cond in flt.items():
        v = _get(doc, k)
        if isinstance(cond, dict) and any(op.startswith("$") for op in cond):
            for op, arg in cond.items():
                if op == "$in" and v not in arg: return False
                if op == "$ne" and v == arg: return False
                if op == "$gte" and not (v is not None and v >= arg): return False
                if op == "$lt" and not (v is not None and v < arg): return False
                if op == "$lte" and not (v is not None and v <= arg): return False
        elif v != cond:
            return False
    return True


class Cursor:
    def __init__(self, docs): self.docs = docs
    def sort(self, key, direction=1):
        self.docs.sort(key=lambda d: (d.get(key) is None, d.get(key)), reverse=direction < 0); return self
    def limit(self, n): self.docs = self.docs[:n]; return self
    def __iter__(self): return iter(copy.deepcopy(self.docs))


class Result:
    def __init__(self, matched=0, inserted_id=None): self.matched_count, self.inserted_id = matched, inserted_id


class Collection:
    def __init__(self): self.docs, self.uniques = [], []

    def create_index(self, keys, unique=False, partialFilterExpression=None, **kw):
        if unique:
            self.uniques.append(([k for k, _ in keys], bool(partialFilterExpression)))

    def _check_unique(self, doc, skip=None):
        for fields, partial in self.uniques:
            vals = tuple(doc.get(f) for f in fields)
            if partial and any(v is None for v in vals): continue
            for d in self.docs:
                if d is skip: continue
                if tuple(d.get(f) for f in fields) == vals: raise DuplicateKeyError("dup")

    def insert_one(self, doc):
        doc.setdefault("_id", ObjectId())
        self._check_unique(doc)
        self.docs.append(copy.deepcopy(doc))
        return Result(inserted_id=doc["_id"])

    def find(self, flt=None, proj=None): return Cursor([d for d in self.docs if _match(d, flt or {})])
    def find_one(self, flt=None, proj=None):
        for d in self.docs:
            if _match(d, flt or {}): return copy.deepcopy(d)

    def _apply(self, d, update):
        for k, v in update.get("$set", {}).items(): d[k] = v
        for k, v in update.get("$inc", {}).items(): d[k] = d.get(k, 0) + v

    def update_one(self, flt, update, upsert=False):
        for d in self.docs:
            if _match(d, flt):
                self._apply(d, update); return Result(1)
        if upsert:
            nd = {k: v for k, v in flt.items() if not isinstance(v, dict)}
            self._apply(nd, update); self.insert_one(nd)
        return Result(0)

    def find_one_and_update(self, flt, update, upsert=False, return_document=False):
        self.update_one(flt, update, upsert)
        return self.find_one(flt)

    def delete_one(self, flt):
        for i, d in enumerate(self.docs):
            if _match(d, flt): del self.docs[i]; return Result(1)
        return Result(0)


class FakeDB:
    def __init__(self): self._c = {}
    def __getattr__(self, name):
        if name.startswith("_"): raise AttributeError(name)
        return self._c.setdefault(name, Collection())


def with_unique_indexes(db):
    db.vendors.create_index([("mobile", 1)], unique=True)
    db.customers.create_index([("vendor_id", 1), ("name_key", 1)], unique=True)
    db.transactions.create_index([("transaction_id", 1)], unique=True)
    db.transactions.create_index([("idempotency_key", 1)], unique=True, partialFilterExpression={"x": 1})
    db.receipts.create_index([("receipt_id", 1)], unique=True)
    db.drafts.create_index([("draft_id", 1)], unique=True)
    return db
