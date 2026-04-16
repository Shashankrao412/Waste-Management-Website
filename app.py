from __future__ import annotations

import json
from pathlib import Path
from threading import Lock
from typing import Any

from flask import Flask, jsonify, request, send_from_directory

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPORTS_FILE = DATA_DIR / "reports.json"

app = Flask(__name__, static_folder=str(BASE_DIR), static_url_path="")
_file_lock = Lock()

SAMPLE_REPORTS = [
    {
        "id": "sample-1",
        "locationName": "Near Connaught Place, Delhi",
        "lat": 28.6315,
        "lng": 77.2167,
        "wasteType": "plastic",
        "severity": "high",
        "description": "Large pile of plastic bags and bottles accumulated near the bus stop.",
        "reporter": "Ravi",
        "photoUrl": "https://source.unsplash.com/900x600/?plastic,waste&sig=11",
        "timestamp": 1700000000000,
        "status": "pending",
    },
    {
        "id": "sample-2",
        "locationName": "Anekal, Bengaluru",
        "lat": 19.0437,
        "lng": 72.8540,
        "wasteType": "mixed",
        "severity": "critical",
        "description": "Industrial and household waste illegally dumped on the roadside.",
        "reporter": "Mahesh",
        "photoUrl": "https://source.unsplash.com/900x600/?garbage,dump&sig=12",
        "timestamp": 1700086400000,
        "status": "pending",
    },
    {
        "id": "sample-3",
        "locationName": "Cubbon Park Entrance, Bengaluru",
        "lat": 12.9763,
        "lng": 77.5929,
        "wasteType": "organic",
        "severity": "medium",
        "description": "Organic waste and food scraps left near the park entrance gate.",
        "reporter": "Nithin",
        "photoUrl": "https://source.unsplash.com/900x600/?food,waste&sig=13",
        "timestamp": 1700172800000,
        "status": "resolved",
    },
]


def _ensure_data_file() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not REPORTS_FILE.exists():
        REPORTS_FILE.write_text(json.dumps(SAMPLE_REPORTS, indent=2), encoding="utf-8")


def _read_reports() -> list[dict[str, Any]]:
    _ensure_data_file()
    with _file_lock:
        raw = REPORTS_FILE.read_text(encoding="utf-8")
        data = json.loads(raw) if raw.strip() else []
    if not isinstance(data, list):
        return []
    data.sort(key=lambda r: r.get("timestamp", 0), reverse=True)
    return data


def _write_reports(reports: list[dict[str, Any]]) -> None:
    with _file_lock:
        REPORTS_FILE.write_text(json.dumps(reports, indent=2), encoding="utf-8")


@app.get("/api/health")
def health() -> Any:
    return jsonify({"ok": True})


@app.get("/api/reports")
def get_reports() -> Any:
    return jsonify(_read_reports())


@app.post("/api/reports")
def create_report() -> Any:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON body"}), 400

    report_id = payload.get("id")
    if not report_id:
        return jsonify({"error": "Field 'id' is required"}), 400

    reports = _read_reports()
    if any(r.get("id") == report_id for r in reports):
        return jsonify({"error": "Report id already exists"}), 409

    reports.insert(0, payload)
    _write_reports(reports)
    return jsonify(payload), 201


@app.put("/api/reports/<report_id>")
def update_report(report_id: str) -> Any:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON body"}), 400

    reports = _read_reports()
    for idx, report in enumerate(reports):
        if report.get("id") == report_id:
            previous_location = report.get("locationName")
            updated = {**report, **payload, "id": report_id}
            reports[idx] = updated
            _write_reports(reports)

            location_updated = (
                "locationName" in payload
                and payload.get("locationName") != previous_location
            )
            message = (
                "Report location updated successfully"
                if location_updated
                else "Report updated successfully"
            )
            return jsonify(
                {
                    "message": message,
                    "locationUpdated": location_updated,
                    "report": updated,
                }
            )

    return jsonify({"error": "Report not found"}), 404


@app.delete("/api/reports/<report_id>")
def delete_report(report_id: str) -> Any:
    reports = _read_reports()
    filtered = [r for r in reports if r.get("id") != report_id]
    if len(filtered) == len(reports):
        return jsonify({"error": "Report not found"}), 404

    _write_reports(filtered)
    return jsonify({"deleted": True, "id": report_id})


@app.get("/")
def root() -> Any:
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/<path:resource>")
def static_files(resource: str) -> Any:
    file_path = BASE_DIR / resource
    if file_path.exists() and file_path.is_file():
        return send_from_directory(BASE_DIR, resource)
    return jsonify({"error": "Not found"}), 404


if __name__ == "__main__":
    _ensure_data_file()
    app.run(host="127.0.0.1", port=5000, debug=True)
