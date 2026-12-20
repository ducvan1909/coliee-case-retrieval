"""Reviewed validator symbols extracted from recorded historical source."""

from hashlib import sha256
import json


def documents_digest(documents):
    return sha256(json.dumps(documents,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def no_duplicate_keys(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Duplicate JSON key: '+key)
        result[key]=value
    return result
