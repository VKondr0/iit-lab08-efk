import json
import os
import sys
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ES = os.environ.get("ES_URL", "http://127.0.0.1:9200")
KIBANA = os.environ.get("KIBANA_URL", "http://127.0.0.1:5601")
APP = os.environ.get("APP_URL", "http://127.0.0.1:8008")
VIEW_ID = "iit-lab08-logs"


def api(url, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = Request(url, data=data, method=method,
                      headers={"Content-Type": "application/json", "kbn-xsrf": "lab08"})
    with urlopen(request, timeout=5) as response:
        return json.load(response)


def wait_for(check, timeout=180):
    end = monotonic() + timeout
    while monotonic() < end:
        try:
            result = check()
            if result:
                return result
        except (URLError, TimeoutError):
            pass
        sleep(1)
    raise RuntimeError("Timed out waiting for the stack")


def emit(route, status):
    try:
        data = api(APP + "/demo/" + route)
        assert status == 200, data
    except HTTPError as exc:
        data = json.load(exc)
        if exc.code == 503 and "request_id" not in data:
            raise
        assert exc.code == status, exc
    assert "request_id" in data, data
    return data["request_id"]


def hits(request_ids, level=None):
    filters = [{"terms": {"request_id": list(request_ids)}}]
    if level is not None:
        filters.append({"term": {"level": level}})
    query = {"query": {"bool": {"filter": filters}}}
    data = api(ES + "/lab08-logs/_search", "POST", query)
    return [hit["_source"] for hit in data["hits"]["hits"]]


def main():
    elastic = wait_for(lambda: api(ES))
    print("Elasticsearch:", elastic["version"]["number"], flush=True)
    api(ES + "/_index_template/iit-lab08", "PUT", {
        "index_patterns": ["lab08-logs"],
        "template": {
            "settings": {"number_of_replicas": 0},
            "mappings": {"properties": {
                **{k: {"type": "keyword"} for k in
                   ("request_id", "service", "level", "route", "environment")},
                "@timestamp": {"type": "date"}, "message": {"type": "text"},
                "status_code": {"type": "integer"}, "duration_ms": {"type": "float"},
            }},
        },
    })
    wait_for(lambda: api(APP + "/health"))
    ids = wait_for(lambda: {
        emit(route, status): (level, status)
        for route, status, level in [("info", 200, "INFO"), ("warn", 429, "WARN"), ("error", 503, "ERROR")]
    })
    events = wait_for(lambda: (found if len(found := hits(ids)) == 3 else None))
    assert {(doc["request_id"]): (doc["level"], doc["status_code"]) for doc in events} == ids
    assert all(doc["environment"] == "local-lab" for doc in events)
    print("Indexed:", ", ".join(sorted(f"{d['level']} {d['status_code']}" for d in events)), flush=True)
    only_error = hits(ids, "ERROR")
    assert len(only_error) == 1 and only_error[0]["status_code"] == 503
    print("Filter level=ERROR: 1 match, HTTP 503", flush=True)
    kibana = wait_for(lambda: (data if (data := api(KIBANA + "/api/status"))["status"]["overall"]["level"] == "available" else None))
    print("Kibana:", kibana["version"]["number"], flush=True)
    saved = api(KIBANA + "/api/data_views/data_view", "POST", {"override": True, "data_view": {
        "id": VIEW_ID, "title": "lab08-logs", "name": "Lab 8 API logs", "timeFieldName": "@timestamp",
    }})
    assert saved["data_view"]["timeFieldName"] == "@timestamp"
    api(KIBANA + "/api/data_views/default", "POST", {"data_view_id": VIEW_ID, "force": True})
    print('Discover: data view "Lab 8 API logs"; KQL level: "ERROR"', flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(f"Lab 8 verification failed: {exc}")
