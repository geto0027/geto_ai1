# shared/gcs.py
import json
from google.cloud import storage

def read_json_local(path: str):
    with open(path, "r") as f:
        return json.load(f)

def read_json_gcs(bucket_name: str, blob_path: str):
    client = storage.Client()
    b = client.bucket(bucket_name)
    bl = b.blob(blob_path)
    return json.loads(bl.download_as_text())
