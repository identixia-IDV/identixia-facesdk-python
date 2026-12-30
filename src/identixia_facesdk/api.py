"""HTTP client for the Identixia FaceSDK service."""
from __future__ import annotations

import json
import urllib.request


class FaceAPI:
    def __init__(self, base: str, token: str):
        self.base = base.rstrip("/")
        self.token = token

    def call(self, path: str, body: dict) -> dict:
        data = json.dumps(body).encode()
        req = urllib.request.Request(
            self.base + path,
            data=data,
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode())

    def detect_faces(self, image_b64: str) -> dict:
        return self.call("/api/face/v1/faces/detect", {
            "schema": "ix.face/1",
            "operation": "detectFaces",
            "input": {"image": {"base64": image_b64}},
        })
