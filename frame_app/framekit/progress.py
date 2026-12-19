"""Progress of a batch run, for the web server or a script that follows the run.

One JSON line per event in <run folder>/progress.jsonl (t_s = seconds since the start of the run):
  {"event": "start",  "steps": [{"step": "model", "label": "..."}, ...]}
  {"event": "step",   "step": "static", "index": 3, "of": 12, "label": "..."}     a step starts
  {"event": "loaded", "step": "static", "index": 3, "of": 12, "label": "..."}     a saved step is reused (--resume)
  {"event": "done",   "step": "static", "index": 3, "of": 12, "label": "..."}     a step is finished
  {"event": "detail", "step": "retrofit_search", "k": 7, "n": 30, "text": "..."}  inside a step (k of n)
  {"event": "end",    "status": "done", "message": ""}                             the run is over
In the console (no batch mode) nothing is written.
"""
import contextlib
import json
import os
import time

_state = {"path": None, "t0": None, "steps": [], "labels": {}, "scope": None}


def start(folder, steps, labels):
    os.makedirs(folder, exist_ok=True)
    _state.update(path=os.path.join(folder, "progress.jsonl"), t0=time.time(), steps=list(steps), labels=dict(labels))
    open(_state["path"], "w", encoding="utf-8").close()
    _write({"event": "start", "steps": [{"step": s, "label": _state["labels"].get(s, s)} for s in _state["steps"]]})


def active():
    return _state["path"] is not None


def _write(event):
    if not active():
        return
    event = dict(event, t_s=round(time.time() - _state["t0"], 2))
    with open(_state["path"], "a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")


def step(name, kind):
    """kind: "step" (starts), "loaded" (reused from a saved run) or "done"."""
    if not active():
        return
    steps = _state["steps"]
    index = steps.index(name) + 1 if name in steps else None
    label = _state["labels"].get(name, name)
    _write({"event": kind, "step": name, "index": index, "of": len(steps), "label": label})
    if kind == "step":
        print(f"[progress] step {index}/{len(steps)}: {label}", flush=True)


@contextlib.contextmanager
def scope(name):
    """While an outer loop reports its own k of n (the trials of the smart search), the details of the functions
    it calls (one layout each) are not written."""
    saved = _state["scope"]
    _state["scope"] = name
    try:
        yield
    finally:
        _state["scope"] = saved


def detail(step_name, k, n, text="", source=None):
    """Inside a step: k of n done (for example the trials of the retrofit search)."""
    if not active() or (_state["scope"] is not None and source != _state["scope"]):
        return
    _write({"event": "detail", "step": step_name, "k": int(k), "n": int(n), "text": str(text)})


def end(status, message=""):
    _write({"event": "end", "status": status, "message": str(message).strip()})
