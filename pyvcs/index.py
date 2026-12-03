"""Index helper API. The repository owns persistence and validation."""
import json

class Index:
    def __init__(self, path):
        self.path = path
    def read(self):
        return json.loads(self.path.read_text()) if self.path.exists() else {}
    def write(self, entries):
        self.path.write_text(json.dumps(entries, indent=2, sort_keys=True))
