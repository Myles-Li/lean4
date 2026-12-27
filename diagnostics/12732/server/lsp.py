"""Synchronous Lean 4 client for diagnostic and editor probes."""

import json
import os
from pathlib import Path
import queue
import subprocess
import tempfile
import threading
import time


def _watchdog(pid):
    """With 'lake serve', the subprocess is Lake and the watchdog is its child."""
    for file in Path(f"/proc/{pid}/task").glob("*/children"):
        for child in file.read_text().split():
            argv = (Path("/proc") / child / "cmdline").read_bytes().split(b"\0")
            if b"--server" in argv:
                return int(child)
    raise RuntimeError("Could not identify the lean --server child of lake serve")


def _worker(pid, root, uri):
    """Optional Linux observation of the live worker and mapped project libraries."""
    try:
        for file in Path(f"/proc/{pid}/task").glob("*/children"):
            for child in file.read_text().split():
                proc = Path("/proc") / child
                argv = (proc / "cmdline").read_bytes().split(b"\0")
                if b"--worker" in argv and uri.encode() in argv:
                    libs = set()
                    prefix = Path(os.environ.get("LEAN_SYSROOT", "/dev/null"))
                    matched = []
                    for line in (proc / "maps").read_text().splitlines():
                        fields = line.split(None, 5)
                        if len(fields) == 6 and fields[5].endswith(".so"):
                            path = Path(fields[5])
                            if root in path.parents:
                                libs.add(str(path.relative_to(root)))
                            if path.name == "libleanshared.so":
                                rel = "lib/lean/libleanshared.so"
                                if (prefix / rel).is_file() and path.samefile(prefix / rel):
                                    matched.append(rel)
                    if (prefix / "bin/lean").is_file() and (proc / "exe").samefile(prefix / "bin/lean"):
                        matched.append("bin/lean")
                    return {"pid": int(child), "project_libraries": sorted(libs),
                            "verified_files": sorted(set(matched))}
    except OSError:
        pass
    return None


class Client:
    """One watchdog, one open document and one outstanding request at a time."""

    def __init__(self, root: Path, lean="lean", timeout=120, via_lake=False):
        self.root, self.lean, self.timeout = root.resolve(), lean, timeout
        self.via_lake = via_lake
        self._inbox = queue.Queue()
        self._next = 0
        self._doc = None
        self.last = None
        self.events = []

    def __enter__(self):
        self._stderr = tempfile.TemporaryFile(dir=self.root)
        try:
            argv = ["lake", "serve"] if self.via_lake else [self.lean, "--server"]
            self.proc = subprocess.Popen(argv, cwd=self.root,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._stderr)
            threading.Thread(target=self._read_loop, daemon=True).start()
            self.initialize = self.request("initialize", {
                "processId": os.getpid(), "rootUri": self.root.as_uri(),
                "capabilities": {"textDocument": {
                    "publishDiagnostics": {"versionSupport": True},
                    "completion": {"completionItem": {"insertReplaceSupport": True}},
                }},
            })
            self.notify("initialized", {})
            self.watchdog = _watchdog(self.proc.pid) if self.via_lake else self.proc.pid
            return self
        except BaseException:
            self._close()
            raise

    def _close(self):
        if hasattr(self, "proc"):
            p = self.proc
            try:
                p.stdin.close()
            except BrokenPipeError:
                pass
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            p.stdout.close()
        self._stderr.seek(0)
        self.stderr = self._stderr.read().decode(errors="replace")
        self._stderr.close()

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc is None:
                self.request("shutdown", None)
                self.notify("exit")
        finally:
            self._close()
        if exc is None and self.proc.returncode != 0:
            raise RuntimeError(f"watchdog exit {self.proc.returncode}: {self.stderr}")

    def _read_loop(self):
        stream = self.proc.stdout
        try:
            while True:
                headers = {}
                while True:
                    line = stream.readline()
                    if not line:
                        raise EOFError("LSP stream closed")
                    if not line.strip():
                        break
                    key, value = line.split(b":", 1)
                    headers[key.lower()] = value.strip()
                body = stream.read(int(headers[b"content-length"]))
                self._inbox.put(json.loads(body))
        except Exception as e:
            self._inbox.put(e)

    def _write(self, **fields):
        data = json.dumps({"jsonrpc": "2.0", **fields}, ensure_ascii=False).encode()
        self.proc.stdin.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
        self.proc.stdin.flush()

    def notify(self, method, params=None):
        self._write(method=method, **({} if params is None else {"params": params}))

    def request(self, method, params):
        self._next += 1
        self._write(id=self._next, method=method, params=params)
        deadline = time.monotonic() + self.timeout
        while True:
            try:
                msg = self._inbox.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty as e:
                raise TimeoutError(f"No response to {method} within {self.timeout}s") from e
            if isinstance(msg, Exception):
                raise msg
            if "method" in msg:
                if "id" in msg:
                    if msg["method"] == "workspace/configuration":
                        self._write(id=msg["id"], result=[None] * len(msg["params"]["items"]))
                    elif msg["method"] in ("client/registerCapability", "window/workDoneProgress/create",
                                           "workspace/semanticTokens/refresh", "workspace/inlayHint/refresh"):
                        self._write(id=msg["id"], result=None)
                    else:
                        self._write(id=msg["id"], error={"code": -32601, "message": "Unsupported"})
                else:
                    self.events.append(msg)
                continue
            if msg["id"] != self._next or "error" in msg:
                raise RuntimeError(f"{method}: {msg}")
            return msg["result"]

    def edit(self, path: Path, text: str, version: int):
        """Open once, then send full-buffer changes. Wait for each before the next."""
        uri = (self.root / path).resolve().as_uri()
        doc = {"uri": uri, "version": version}
        self.events.clear()
        if self._doc is None:
            self.notify("textDocument/didOpen",
                {"textDocument": {**doc, "languageId": "lean4", "text": text}})
        else:
            if self._doc["uri"] != uri or self._doc["version"] >= version:
                raise ValueError("Expected the same document with a newer version")
            self.notify("textDocument/didChange",
                {"textDocument": doc, "contentChanges": [{"text": text}]})
        self._doc = doc
        reply = self.request("textDocument/waitForDiagnostics", doc)
        publications, progress = [], []
        for e in self.events:
            p = e.get("params", {})
            if e["method"] == "textDocument/publishDiagnostics" and all(
                    p.get(k) == v for k, v in doc.items()):
                if p.get("isIncremental"):
                    raise RuntimeError("Client did not negotiate incremental diagnostics")
                publications.append(p)
            if e["method"] == "$/lean/fileProgress" and p["textDocument"] == doc:
                if any(x.get("kind") == 2 for x in p["processing"]):
                    raise RuntimeError(f"Fatal file progress for {doc}: {publications}")
                progress.append(p)
        if reply != {} or not publications or not progress or progress[-1]["processing"]:
            raise RuntimeError(f"Incomplete synchronization for {doc}: {reply}, {self.events}")
        self.last = {
            "watchdog": self.watchdog, "worker": _worker(self.watchdog, self.root, uri),
            "waitForDiagnostics": {"params": doc, "result": reply},
            "publication_sizes": [len(p["diagnostics"]) for p in publications],
            "fileProgress": progress[-1], "publishDiagnostics": publications[-1],
        }
        return publications[-1]["diagnostics"]
