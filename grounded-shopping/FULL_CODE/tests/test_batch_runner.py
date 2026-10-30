"""Concurrent evaluation must preserve per-conversation order and isolate call logs."""

import json
import threading

import run


def test_batch_runner_keeps_state_and_usage_separate(monkeypatch, tmp_path):
    barrier = threading.Barrier(2)

    class Model:
        def __init__(self, *args):
            self.calls = []

    class Assistant:
        def __init__(self, settings, model):
            self.model = model
            self.history = {}

        def respond(self, question, cid):
            if not self.history:
                barrier.wait(timeout=5)
            previous = list(self.history.get(cid, []))
            self.history.setdefault(cid, []).append(question)
            self.model.calls.append(question)
            return (
                {"action": "answer", "latency_ms": 0, "previous": previous},
                {"calls": list(self.model.calls)},
            )

    monkeypatch.setattr(run, "LocalModel", Model)
    monkeypatch.setattr(run, "ShoppingAssistant", Assistant)
    rows = [
        {"conversation_id": cid, "question_id": f"{cid}-{turn}", "question_text": f"{cid}:{turn}"}
        for cid in ("a", "b")
        for turn in (1, 2)
    ]
    output = tmp_path / "predictions.jsonl"
    run.batch_predict(None, None, rows, 2, output)
    results = [json.loads(line) for line in output.read_text().splitlines()]
    traces = [
        json.loads(line) for line in output.with_stem("predictions_traces").read_text().splitlines()
    ]
    assert [r["previous"] for r in results] == [[], ["a:1"], [], ["b:1"]]
    assert [r["calls"] for r in traces] == [["a:1"], ["a:1", "a:2"], ["b:1"], ["b:1", "b:2"]]
    assert [r["question_id"] for r in results] == [r["question_id"] for r in rows]
