from langgraph.graph import StateGraph, START, END
from .state import ProjectBuilderState
from . import agents


def build_graph():
    graph = StateGraph(ProjectBuilderState)
    for name in ("architect", "coder", "verifier", "fixer", "packager"):
        graph.add_node(name, getattr(agents, f"{name}_node"))
    graph.add_edge(START, "architect")
    graph.add_edge("architect", "coder")
    graph.add_conditional_edges("coder", lambda s: "coder" if s["current_file_index"] < len(s["file_blueprint"]) else "verifier", {"coder": "coder", "verifier": "verifier"})
    graph.add_conditional_edges("verifier", lambda s: "packager" if s["build_passed"] or s["retry_count"] >= s["max_retries"] else "fixer", {"packager": "packager", "fixer": "fixer"})
    graph.add_edge("fixer", "verifier")
    graph.add_edge("packager", END)
    return graph.compile()


project_graph = build_graph()
