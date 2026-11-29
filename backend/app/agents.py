import json
import os
import re
from pathlib import Path
from langchain_groq import ChatGroq
from .state import ArchitecturePlan, GeneratedFileOutput, FixOutput
from .tools import read_workspace_file, write_workspace_file, run_verification_command, create_project_zip


def get_llm(temperature: float = 0.1):
    return ChatGroq(model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"), temperature=temperature)


def architect_node(state):
    prompt = f"Design a runnable software project for this request: {state['user_prompt']}. Return a concise 6-12 file blueprint ordered by dependencies. Include backend and frontend folders and a root README when requested. Ensure real implementations, tests where appropriate, and a safe verification command."
    plan = get_llm().with_structured_output(ArchitecturePlan).invoke(prompt)
    return {"project_name": re.sub(r"[^a-z0-9-]+", "-", plan.project_name.lower()).strip("-") or "generated-project",
            "tech_stack": plan.tech_stack, "summary": plan.summary,
            "api_contracts": [x.model_dump() for x in plan.api_contracts],
            "file_blueprint": [x.model_dump() for x in plan.file_blueprint],
            "verify_command": plan.verify_command, "current_file_index": 0,
            "completed_files": [], "file_summaries": {}}


def coder_node(state):
    item = state["file_blueprint"][state["current_file_index"]]
    prompt = (f"Write the complete contents for {item['path']} ({item['purpose']}). Project request: {state['user_prompt']}\n"
              f"Stack: {state.get('tech_stack')}\nAPI contracts: {json.dumps(state.get('api_contracts', []))}\n"
              f"Other files and summaries: {json.dumps(state.get('file_summaries', {}))}\n"
              "Return production-usable code, no TODOs, placeholders, or stubs.")
    result = get_llm().with_structured_output(GeneratedFileOutput).invoke(prompt)
    write_workspace_file(state["workspace_dir"], item["path"], result.content)
    return {"current_file_index": state["current_file_index"] + 1,
            "completed_files": state.get("completed_files", []) + [item["path"]],
            "file_summaries": {**state.get("file_summaries", {}), item["path"]: result.summary}}


def verifier_node(state):
    passed, logs = run_verification_command(state["workspace_dir"], state.get("verify_command", "python -m compileall ."))
    return {"build_passed": passed, "build_logs": logs}


def fixer_node(state):
    prompt = (f"Fix the verification failure in this project. Logs:\n{state.get('build_logs','')}\n"
              f"Files: {json.dumps(state.get('completed_files', []))}\nRequest: {state['user_prompt']}\n"
              "Return one corrected existing file path and its complete contents.")
    fix = get_llm().with_structured_output(FixOutput).invoke(prompt)
    write_workspace_file(state["workspace_dir"], fix.target_path, fix.content)
    return {"file_summaries": {**state.get("file_summaries", {}), fix.target_path: fix.summary},
            "retry_count": state.get("retry_count", 0) + 1}


def packager_node(state):
    outputs = Path(__file__).resolve().parents[1] / "outputs"
    filename = f"{state['job_id']}_{state.get('project_name','project')}.zip"
    try:
        create_project_zip(state["workspace_dir"], str(outputs / filename))
    finally:
        import shutil
        shutil.rmtree(state["workspace_dir"], ignore_errors=True)
    return {"zip_filename": filename}
