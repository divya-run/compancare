"""Offline tests for the agent's tools and HTTP surface (no NVIDIA key or network)."""
import json

from fastapi.testclient import TestClient

import server


def call(name, **args):
    return json.loads(server.run_tool(name, args))


def test_red_flag_symptom_escalates():
    result = call("check_escalation_criteria", symptoms=["patient unresponsive", "mild nausea"])
    assert result["escalate"] is True
    assert result["matched"] == ["patient unresponsive"]


def test_routine_symptoms_do_not_escalate():
    result = call("check_escalation_criteria", symptoms=["slight fatigue", "asked for water"])
    assert result["escalate"] is False
    assert result["matched"] == []


def test_protocol_lookup_matches_concern():
    assert "warm compress" in call("lookup_care_protocol", scenario="chemo", concern="IV infiltration at site")["protocol"]


def test_protocol_lookup_falls_back_to_default():
    assert call("lookup_care_protocol", scenario="chemo", concern="something unusual")["protocol"] == server.PROTOCOLS["default"]


def test_support_tip_comes_from_library():
    assert call("get_caregiver_support_tip", situation="long infusion")["tip"] in server.TIPS


def test_unknown_tool_returns_error():
    assert "error" in call("not_a_tool")


def test_dashboard_and_status_are_served():
    client = TestClient(server.app)
    assert client.get("/dashboard/").status_code == 200
    assert client.get("/status").json()["frames"] == 0


def test_dashboard_chat_question_gets_answer(monkeypatch):
    async def fake_answer(question):
        return f"answer to: {question}"

    monkeypatch.setattr(server, "answer_question", fake_answer)
    client = TestClient(server.app)
    with client.websocket_connect("/ws/dashboard") as ws:
        assert ws.receive_json()["type"] == "status"
        ws.send_json({"type": "query", "text": "What should I watch for?"})
        assert ws.receive_json() == {"type": "query_response", "message": "answer to: What should I watch for?"}
