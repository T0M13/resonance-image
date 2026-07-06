from __future__ import annotations

import json
import mimetypes
import uuid
from urllib import error, parse, request


class ComfyError(RuntimeError):
    pass


class ComfyClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def json_request(self, method: str, path: str, payload: dict | None = None, timeout: int = 10) -> dict:
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = request.Request(self._url(path), data=data, method=method, headers=headers)
        try:
            with request.urlopen(req, timeout=timeout) as response:
                raw = response.read()
        except (error.URLError, TimeoutError, OSError) as exc:
            raise ComfyError(str(exc)) from exc
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ComfyError(f"Invalid ComfyUI JSON from {path}") from exc

    def is_up(self) -> bool:
        try:
            self.json_request("GET", "/system_stats", timeout=2)
            return True
        except ComfyError:
            return False

    def system_stats(self, timeout: float = 1.0) -> dict | None:
        try:
            return self.json_request("GET", "/system_stats", timeout=timeout)
        except ComfyError:
            return None

    def queue(self) -> dict | None:
        try:
            return self.json_request("GET", "/queue", timeout=3)
        except ComfyError:
            return None

    def queue_prompt(self, workflow: dict, client_id: str | None = None) -> dict:
        return self.json_request(
            "POST",
            "/prompt",
            {"prompt": workflow, "client_id": client_id or str(uuid.uuid4())},
            timeout=20,
        )

    def history(self, prompt_id: str) -> dict:
        return self.json_request("GET", f"/history/{parse.quote(prompt_id)}", timeout=10)

    def fetch_image(self, filename: str, subfolder: str = "", folder_type: str = "output") -> tuple[bytes, str]:
        query = parse.urlencode({"filename": filename, "subfolder": subfolder, "type": folder_type})
        req = request.Request(self._url(f"/view?{query}"), method="GET")
        try:
            with request.urlopen(req, timeout=30) as response:
                data = response.read()
                content_type = response.headers.get_content_type()
        except error.URLError as exc:
            raise ComfyError(str(exc)) from exc
        return data, content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"

    def upload_image(self, data: bytes, filename: str, overwrite: bool = True, subfolder: str = "") -> dict:
        boundary = f"----resonance-image-{uuid.uuid4().hex}"
        mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        chunks = [
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="image"; filename="{filename}"\r\n'.encode(),
            f"Content-Type: {mime}\r\n\r\n".encode(),
            data,
            b"\r\n",
            f"--{boundary}\r\n".encode(),
            b'Content-Disposition: form-data; name="type"\r\n\r\ninput\r\n',
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="subfolder"\r\n\r\n{subfolder}\r\n'.encode(),
            f"--{boundary}\r\n".encode(),
            b'Content-Disposition: form-data; name="overwrite"\r\n\r\n',
            (b"true" if overwrite else b"false"),
            b"\r\n",
            f"--{boundary}--\r\n".encode(),
        ]
        body = b"".join(chunks)
        req = request.Request(
            self._url("/upload/image"),
            data=body,
            method="POST",
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        try:
            with request.urlopen(req, timeout=30) as response:
                raw = response.read()
        except error.URLError as exc:
            raise ComfyError(str(exc)) from exc
        return json.loads(raw.decode("utf-8")) if raw else {}
