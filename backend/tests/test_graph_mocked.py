import os
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import agents
from app.graph import build_graph
from app.main import app, OUTPUTS
from app.tools import safe_resolve_path


class FakeLLM:
    def with_structured_output(self, schema):
        self.schema = schema
        return self

    def invoke(self, prompt):
        if self.schema is agents.ArchitecturePlan:
            return agents.ArchitecturePlan(project_name="mock-project", tech_stack="Python", summary="Mocked app",
                api_contracts=[], file_blueprint=[{"path": "main.py", "purpose": "Application entrypoint", "layer": "backend"}],
                verify_command="python -m compileall .")
        if self.schema is agents.GeneratedFileOutput:
            return agents.GeneratedFileOutput(content="print('ready')\n", summary="Runnable entrypoint")
        return agents.FixOutput(target_path="main.py", content="print('fixed')\n", summary="Fixed verification issue")


def test_full_mocked_self_healing_cycle(monkeypatch, tmp_path):
    monkeypatch.setattr(agents, "get_llm", lambda temperature=0.1: FakeLLM())
    attempts = iter([(False, "simulated failure"), (True, "verification passed")])
    monkeypatch.setattr(agents, "run_verification_command", lambda *args, **kwargs: next(attempts))
    state = {"job_id": "a1b2c3d4e5f6", "user_prompt": "Create a tiny app", "workspace_dir": str(tmp_path / "workspace"), "retry_count": 0, "max_retries": 2}
    Path(state["workspace_dir"]).mkdir()
    updates = list(build_graph().stream(state, stream_mode="updates"))
    stages = [next(iter(item)) for item in updates]
    assert stages == ["architect", "coder", "verifier", "fixer", "verifier", "packager"]
    final = updates[-1]["packager"]
    archive = OUTPUTS / final["zip_filename"]
    try:
        assert archive.exists()
        with zipfile.ZipFile(archive) as zf:
            assert zf.read("main.py").decode().replace("\r\n", "\n") == "print('fixed')\n"
        assert not Path(state["workspace_dir"]).exists()
    finally:
        archive.unlink(missing_ok=True)


def test_path_traversal_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        safe_resolve_path(str(tmp_path), "../outside.txt")
    with pytest.raises(ValueError):
        safe_resolve_path(str(tmp_path), str((tmp_path.parent / "outside.txt").resolve()))


def test_health_and_download_endpoints(monkeypatch, tmp_path):
    client = TestClient(app)
    assert client.get("/api/health").json() == {"status": "ok"}
    monkeypatch.setattr("app.main.OUTPUTS", tmp_path)
    filename = "a1b2c3d4e5f6_demo.zip"
    (tmp_path / filename).write_bytes(b"zip-data")
    response = client.get(f"/api/download/{filename}")
    assert response.status_code == 200 and response.content == b"zip-data"
    assert client.get("/api/download/../secret.zip").status_code in (400, 404)
    assert client.get("/api/download/a1b2c3d4e5f6_demo.zip/../../secret").status_code in (400, 404)
