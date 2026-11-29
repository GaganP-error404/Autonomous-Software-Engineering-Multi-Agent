from typing import TypedDict
from pydantic import BaseModel, Field


class PlannedFile(BaseModel):
    path: str
    purpose: str
    layer: str


class APIContract(BaseModel):
    method: str
    path: str
    request_body: str = ""
    response_body: str = ""


class ArchitecturePlan(BaseModel):
    project_name: str
    tech_stack: str
    summary: str
    api_contracts: list[APIContract] = Field(default_factory=list)
    file_blueprint: list[PlannedFile]
    verify_command: str = "python -m compileall ."


class GeneratedFileOutput(BaseModel):
    content: str
    summary: str


class FixOutput(BaseModel):
    target_path: str
    content: str
    summary: str


class ProjectBuilderState(TypedDict, total=False):
    job_id: str
    user_prompt: str
    workspace_dir: str
    project_name: str
    tech_stack: str
    summary: str
    api_contracts: list[dict]
    file_blueprint: list[dict]
    current_file_index: int
    completed_files: list[str]
    file_summaries: dict[str, str]
    verify_command: str
    build_passed: bool
    build_logs: str
    retry_count: int
    max_retries: int
    zip_filename: str
