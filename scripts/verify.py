"""Test a running local API. Only a new temporary note is modified or deleted."""
import argparse
import sys
import uuid

import httpx


def expect(response, code=200):
    if response.status_code != code:
        raise RuntimeError(f"{response.request.method} {response.request.url.path} returned "
                           f"{response.status_code}, expected {code}. {response.text[:300]}")
    if code not in (204, 404):
        return response.json()


def check(api, ask):
    expect(api.get("/health"))
    print("PASS   API and database")
    sample = {"title": f"Test {uuid.uuid4().hex}", "content": "Temporary note"}
    note = expect(api.post("/notes", json=sample), 201)
    path = f"/notes/{note['id']}"
    try:
        if expect(api.get(path)) != note or note not in expect(api.get("/notes", params={"q": sample["title"]})):
            raise RuntimeError("The created note could not be read back.")
        sample["content"] = "Updated"
        expect(api.put(path, json=sample))
        if expect(api.get(path))["content"] != sample["content"]:
            raise RuntimeError("Note update did not persist.")
    finally:
        expect(api.delete(path), 204)
    expect(api.get(path), 404)
    print("PASS   Create, list, read, replace, delete and 404")
    status = expect(api.get("/ai/status"))
    print(f"MODEL  {status['model']} / {status['status']} / {status['detail']}")
    if ask:
        item = expect(api.post("/ai/ask", json={"question": "What is CRUD? Reply in one sentence."}))
        if not item["answer"].strip() or item not in expect(api.get("/ai/history", params={"limit": 10})):
            raise RuntimeError("Answer was empty or could not be found in recent history.")
        print(f"PASS   Answer saved as history ID {item['id']}")
        print(item["answer"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ai", action="store_true", help="Also ask Llama and keep one Q&A row.")
    args = parser.parse_args()
    try:
        with httpx.Client(base_url="http://127.0.0.1:8000", timeout=350, trust_env=False) as client:
            check(client, args.ai)
    except (httpx.HTTPError, RuntimeError) as error:
        sys.exit(f"CHECK FAILED   {error}")
