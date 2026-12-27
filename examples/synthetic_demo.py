"""A self-contained, synthetic offline demonstration of ClientRadar's local verifier."""
from pathlib import Path
import json
import tempfile
from unittest.mock import patch

from clientradar.local_verifier34 import LocalVerifier

ROWS = [
    {"id":"demo-01","group":"agency","name":"Example Aurora Studio","city":"Baghdad",
     "status":"pending","profile":"https://aurora.example.org/",
     "observation":"Synthetic marketing business; evidence incomplete."},
    {"id":"demo-02","group":"agency","name":"Example Beacon Studio","city":"Baghdad",
     "status":"excluded","profile":"https://beacon.example.org/",
     "radar_replay":{"persisted":{"status":"excluded","outreach_allowed":False,"draft_empty":True}}},
]

def main():
    with tempfile.TemporaryDirectory(prefix="clientradar-demo-") as folder:
        root=Path(folder)
        imports=root/"imports"
        imports.mkdir()
        (imports/"demo.json").write_text(json.dumps({"rows":ROWS}),encoding="utf-8")
        before=(imports/"demo.json").read_bytes()
        radar=LocalVerifier(root/"data",imports)
        imported=radar.import_snapshot({"filename":"demo.json","authorized":True})
        found=radar.search({"dataset":"archive","query":"Aurora"})
        reviewed=radar.batch({"dataset":"archive","all":True})
        assert (imports/"demo.json").read_bytes()==before
        assert imported["indexed_agencies"]==2
        assert found["count"]==1 and found["rows"][0]["name"]==ROWS[0]["name"]
        assert reviewed["count"]==2 and reviewed["qualified"]==0
        assert reviewed["decisions"]["archived_native_exclusion"]==1
        assert all(not row["outreach_allowed"] for row in reviewed["rows"])
        assert imported["network_requests"]==found["network_requests"]==0
        assert imported["ai_calls"]==found["ai_calls"]==0
        print("ClientRadar / offline verifier")
        print("Dataset: synthetic; no real businesses or contacts")
        print()
        print(f"01  Import    {imported['indexed_agencies']} agency records indexed")
        print(f"02  Search    Aurora → {found['count']} match")
        print(f"              {found['rows'][0]['name']} · Baghdad")
        print(f"03  Review    {reviewed['count']} records reviewed")
        print(f"              {reviewed['decisions']['archived_native_exclusion']} archived exclusion kept")
        print(f"              {reviewed['qualified']} qualified; no new live evidence")
        print()
        print("AI calls: 0   Network requests: 0   Outreach: disabled")
        print("PASS · evidence preserved; temporary index removed on exit")

if __name__=="__main__":
    with patch("socket.socket.connect",side_effect=AssertionError("Network disabled in demo")), \
         patch("socket.create_connection",side_effect=AssertionError("Network disabled in demo")):
        main()
