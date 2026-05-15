#!/usr/bin/env python3
"""Standalone evaluation runner for AI Telco Engineer tasks.

Copies the required support files into the agent's workspace directory
and runs eval.py there, so that imports resolve correctly — no Docker needed.

Usage:
    python run_eval.py --task <task_folder> --workspace <workspace_dir> --file draft.py
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

# Files/dirs to copy from each task's eval/ subdirectory into the workspace.
# Each entry is (relative path inside task folder, name to use in workspace).
_EVAL_FILES: dict[str, list[tuple[str, str]]] = {
    "channel_estimation": [
        ("eval/eval.py",           "eval.py"),
        ("eval/link_config.py",    "link_config.py"),
        ("eval/bler_perf_csi.pkl", "bler_perf_csi.pkl"),
    ],
    "channel_estimation_cov": [
        ("eval/eval.py",           "eval.py"),
        ("eval/link_config.py",    "link_config.py"),
        ("eval/bler_perf_csi.pkl", "bler_perf_csi.pkl"),
        ("eval/channel_cov.pkl",   "channel_cov.pkl"),
        ("channel_cov.pkl",        "channel_cov.pkl"),  # also at task root
    ],
    "link_adaptation": [
        ("eval/eval.py",   "eval.py"),
        ("eval/utils.py",  "utils.py"),
        ("eval/data",      "data"),          # whole data/ dir
    ],
}


def _detect_task(task_folder: Path) -> str:
    name = task_folder.name
    for key in _EVAL_FILES:
        if key == name or name.startswith(key):
            return key
    return ""


def _ensure_la_trajectories(task_folder: Path, workspace: Path) -> str | None:
    """Generate link_adaptation training trajectories if missing."""
    traj = workspace / "data" / "trajectories_training.pkl"
    if traj.exists():
        return None
    gen = task_folder / "eval" / "gen_traces.py"
    if not gen.exists():
        return "gen_traces.py not found; cannot generate trajectories"
    data_dir = workspace / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(
        [sys.executable, str(gen)],
        cwd=str(data_dir),
        capture_output=True, text=True, timeout=180,
    )
    if r.returncode != 0:
        return f"gen_traces.py failed:\n{r.stderr[:1000]}"
    return None


def run_eval(task_folder: Path, workspace: Path, source_file: str) -> str:
    task_folder = task_folder.resolve()
    workspace = workspace.resolve()
    workspace.mkdir(parents=True, exist_ok=True)

    task_name = _detect_task(task_folder)
    if not task_name:
        return f"FAILURE,\nUnknown task '{task_folder.name}'. Expected: {list(_EVAL_FILES)}"

    # Copy support files into workspace
    for src_rel, dst_name in _EVAL_FILES[task_name]:
        src = task_folder / src_rel
        dst = workspace / dst_name
        if src.is_dir():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(str(src), str(dst))
        elif src.exists():
            shutil.copy(str(src), str(dst))

    # link_adaptation: generate trajectories if not present
    if task_name == "link_adaptation":
        err = _ensure_la_trajectories(task_folder, workspace)
        if err:
            return f"FAILURE,\n{err}"

    eval_script = workspace / "eval.py"
    if not eval_script.exists():
        return f"FAILURE,\neval.py not found in task {task_folder.name}"

    source_path = workspace / source_file
    if not source_path.exists():
        return f"FAILURE,\n{source_file} not found in workspace {workspace}"

    result = subprocess.run(
        [sys.executable, str(eval_script), source_file],
        cwd=str(workspace),
        capture_output=True,
        text=True,
        timeout=600,
    )

    output = (result.stdout or "").strip()
    if not output:
        stderr = (result.stderr or "").strip()[:2000]
        return f"FAILURE,\nNo output from eval.py\n{stderr}"

    return output


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AI Telco Engineer eval runner — no Docker required"
    )
    parser.add_argument("--task", required=True, help="Absolute path to task folder")
    parser.add_argument("--workspace", required=True, help="Workspace directory for this agent run")
    parser.add_argument("--file", default="draft.py", help="Source file name inside workspace")
    args = parser.parse_args()

    result = run_eval(Path(args.task), Path(args.workspace), args.file)
    print(result)
    sys.exit(0 if result.startswith("SUCCESS") else 1)


if __name__ == "__main__":
    main()
