"""Read-only, offline public API approval manifest validation."""
import json
from datetime import date
from pathlib import Path

REGISTRY = Path(__file__).with_name("approved_services.json")
def validate(data):
    if data.get("schema_version") != 1 or len(data.get("services", [])) != 10:
        raise ValueError("Expected schema version 1 with ten services")
    seen = set()
    for item in data["services"]:
        required = {"id","agency","name","approved_on","expires_on","endpoint_status"}
        if not required.issubset(item) or item["id"] in seen:
            raise ValueError("Missing fields or duplicate id")
        seen.add(item["id"])
        if item["agency"] not in {"KAMCO","MOLIT"}:
            raise ValueError("Invalid provider")
        if item["endpoint_status"] not in {"VERIFY_GUIDE","OFFICIAL_CATALOG"}:
            raise ValueError("Unsupported verification state")
        if date.fromisoformat(item["approved_on"]) >= date.fromisoformat(item["expires_on"]):
            raise ValueError("Invalid dates")
        if any(k in item for k in ("serviceKey","api_key","token","secret","authorization")):
            raise ValueError("No credentials in repository")
        if "base_url" in item and not item["base_url"].startswith("https://apis.data.go.kr/"):
            raise ValueError("Unofficial API URL")
    return len(seen)
if __name__ == "__main__":
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    print("Approved API registrations:", validate(data))
