from __future__ import annotations

from pathlib import Path
import argparse
import json
import mimetypes
import os
import sys
import time
from typing import Any
from urllib import error, parse, request


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOP_PATH = ROOT / "data" / "sop" / "contract-management-sop.md"
DEFAULT_DATASET_NAME = "knowledge-deduction-contract-sop"


def main() -> int:
    args = parse_args()
    api_key = args.api_key or os.getenv("RAGFLOW_API_KEY", "")
    if not api_key:
        print("RAGFLOW_API_KEY is required.", file=sys.stderr)
        return 2

    client = RagflowAdminClient(args.base_url, api_key, args.timeout)
    dataset = client.find_dataset(args.dataset_name)
    if dataset:
        print(f"Use existing dataset: {dataset['name']} ({dataset['id']})")
    else:
        dataset = client.create_dataset(args.dataset_name)
        print(f"Created dataset: {dataset['name']} ({dataset['id']})")

    document = client.find_document(dataset["id"], args.sop_path.name)
    if document:
        print(f"Use existing document: {document['name']} ({document['id']})")
    else:
        document = client.upload_document(dataset["id"], args.sop_path)
        print(f"Uploaded document: {document['name']} ({document['id']})")

    if document.get("run") not in {"DONE", "RUNNING", "2", "1"}:
        client.parse_documents(dataset["id"], [document["id"]])
        print("Started parsing document.")

    latest_document = client.wait_document(dataset["id"], document["id"], args.poll_seconds)
    print(f"Document parse status: {latest_document.get('run', 'UNKNOWN')}")
    print()
    print("Use these variables before starting the backend:")
    print(f'$env:RAGFLOW_BASE_URL="{args.base_url}"')
    print(f'$env:RAGFLOW_API_KEY="{api_key}"')
    print(f'$env:RAGFLOW_DATASET_IDS="{dataset["id"]}"')
    print(f'$env:RAGFLOW_DOCUMENT_IDS="{document["id"]}"')
    print('$env:RAGFLOW_SIMILARITY_THRESHOLD="0.0"')
    print('$env:RAGFLOW_KEYWORD="true"')
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Upload the MVP SOP to RAGFlow and start parsing it.")
    parser.add_argument("--base-url", default=os.getenv("RAGFLOW_BASE_URL", "http://127.0.0.1:8080").rstrip("/"))
    parser.add_argument("--api-key", default=os.getenv("RAGFLOW_API_KEY", ""))
    parser.add_argument("--dataset-name", default=os.getenv("RAGFLOW_SOP_DATASET_NAME", DEFAULT_DATASET_NAME))
    parser.add_argument("--sop-path", type=Path, default=DEFAULT_SOP_PATH)
    parser.add_argument("--timeout", type=float, default=float(os.getenv("RAGFLOW_TIMEOUT_SECONDS", "30")))
    parser.add_argument("--poll-seconds", type=float, default=60.0)
    return parser.parse_args()


class RagflowAdminClient:
    def __init__(self, base_url: str, api_key: str, timeout_seconds: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def find_dataset(self, name: str) -> dict[str, Any] | None:
        data = self._request_json("GET", "/api/v1/datasets")
        for item in data.get("data", []):
            if item.get("name") == name:
                return item
        return None

    def create_dataset(self, name: str) -> dict[str, Any]:
        payload = {
            "name": name,
            "description": "SOP corpus for the knowledge deduction form filling demo.",
            "chunk_method": "naive",
            "parser_config": {
                "chunk_token_num": 256,
                "delimiter": "\n##",
                "auto_keywords": 0,
                "auto_questions": 0,
                "raptor": {"use_raptor": False},
                "graphrag": {"use_graphrag": False},
            },
        }
        data = self._request_json("POST", "/api/v1/datasets", payload)
        return data["data"]

    def find_document(self, dataset_id: str, name: str) -> dict[str, Any] | None:
        data = self._request_json("GET", f"/api/v1/datasets/{dataset_id}/documents")
        for item in _extract_document_list(data):
            if item.get("name") == name or item.get("location") == name:
                return item
        return None

    def upload_document(self, dataset_id: str, path: Path) -> dict[str, Any]:
        boundary = f"----KnowledgeDeduction{int(time.time() * 1000)}"
        mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        body = b"".join(
            [
                f"--{boundary}\r\n".encode(),
                f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'.encode(),
                f"Content-Type: {mime_type}\r\n\r\n".encode(),
                path.read_bytes(),
                b"\r\n",
                f"--{boundary}--\r\n".encode(),
            ]
        )
        data = self._request_json(
            "POST",
            f"/api/v1/datasets/{dataset_id}/documents",
            raw_body=body,
            content_type=f"multipart/form-data; boundary={boundary}",
        )
        return data["data"][0]

    def parse_documents(self, dataset_id: str, document_ids: list[str]) -> None:
        self._request_json("POST", f"/api/v1/datasets/{dataset_id}/chunks", {"document_ids": document_ids})

    def wait_document(self, dataset_id: str, document_id: str, poll_seconds: float) -> dict[str, Any]:
        deadline = time.time() + poll_seconds
        latest: dict[str, Any] | None = None
        while time.time() <= deadline:
            latest = self._get_document(dataset_id, document_id)
            if latest and latest.get("run") not in {"UNSTART", "RUNNING", "0", "1"}:
                return latest
            time.sleep(2)
        return latest or {"id": document_id, "run": "UNKNOWN"}

    def _get_document(self, dataset_id: str, document_id: str) -> dict[str, Any] | None:
        query = parse.urlencode({"id": document_id})
        data = self._request_json("GET", f"/api/v1/datasets/{dataset_id}/documents?{query}")
        documents = _extract_document_list(data)
        return documents[0] if documents else None

    def _request_json(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        raw_body: bytes | None = None,
        content_type: str = "application/json",
    ) -> dict[str, Any]:
        body = raw_body
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = request.Request(
            f"{self.base_url}{path}",
            data=body,
            method=method,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": content_type,
            },
        )
        try:
            with request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw = resp.read().decode("utf-8")
        except error.URLError as exc:
            raise RuntimeError(f"RAGFlow request failed: {exc}") from exc

        data = json.loads(raw)
        if data.get("code") not in (0, None):
            raise RuntimeError(f"RAGFlow request failed: {data.get('message')}")
        return data


def _extract_document_list(data: dict[str, Any]) -> list[dict[str, Any]]:
    value = data.get("data")
    if isinstance(value, dict):
        docs = value.get("docs") or value.get("documents")
        return docs if isinstance(docs, list) else []
    return value if isinstance(value, list) else []


if __name__ == "__main__":
    raise SystemExit(main())
