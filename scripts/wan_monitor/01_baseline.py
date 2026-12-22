import json
import socket
import urllib.request
from pathlib import Path
from datetime import datetime

result = {
    "experiment": "DR-01",
    "phase": "baseline",
    "hostname": socket.gethostname(),
    "timestamp": datetime.now().astimezone().isoformat()
}

try:
    with urllib.request.urlopen(
        "http://192.168.20.10/health", timeout=5
    ) as response:
        result["http_status"] = response.status
        result["response"] = json.loads(response.read())
        result["status"] = (
            "PASSED"
            if response.status == 200
            and result["response"].get("status") == "healthy"
            else "FAILED"
        )
except Exception as exc:
    result["status"] = "FAILED"
    result["error"] = str(exc)

output = Path(__file__).parent / "DR01_baseline.json"
output.write_text(json.dumps(result, indent=4), encoding="utf-8")

print(json.dumps(result, indent=4))
print("Evidence saved:", output)
