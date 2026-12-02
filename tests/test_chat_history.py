import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.api import routes_chat
from app.main import app
from app.schemas import ChatRequest, ChatResponse, MAX_CHAT_HISTORY_CHARS
from frontend.api_client import ask_question, prepare_chat_history


class ChatHistoryTests(unittest.TestCase):
    def test_long_assistant_response_is_valid_history(self) -> None:
        assistant_response = "Workout step. " * 400
        request = ChatRequest(
            question="What comes next?",
            history=[{"role": "assistant", "content": assistant_response}],
        )
        self.assertEqual(request.history[0].content, assistant_response)
        self.assertGreater(len(request.history[0].content), 2000)

    def test_chat_endpoint_accepts_long_workout_context(self) -> None:
        history = [{"role": "assistant", "content": "Workout step. " * 400}]
        client = TestClient(app)
        with patch.object(
            routes_chat,
            "answer_coaching_question",
            return_value=ChatResponse(answer="Here is the next step.", sources=[]),
        ) as answer:
            response = client.post(
                "/api/chat",
                json={
                    "question": "What comes next?",
                    "history": history,
                    "mode": "coach",
                },
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(answer.call_args.args[1][0].content), len(history[0]["content"]))

    def test_history_budget_keeps_newest_complete_turns(self) -> None:
        history = [
            {"role": "user", "content": "x" * 28_000},
            {"role": "assistant", "content": "A full workout guide. " * 250},
        ]
        prepared = prepare_chat_history(history)
        self.assertEqual(prepared, history[1:])
        self.assertLessEqual(
            sum(len(turn["content"]) for turn in prepared),
            MAX_CHAT_HISTORY_CHARS,
        )

    def test_current_question_is_not_truncated(self) -> None:
        question = "q" * 2000
        response = Mock()
        response.ok = True
        response.status_code = 200
        response.json.return_value = {"answer": "Ready.", "sources": []}
        with patch("frontend.api_client.requests.request", return_value=response) as request:
            ask_question(question, [{"role": "assistant", "content": "A" * 5000}])
        self.assertEqual(request.call_args.kwargs["json"]["question"], question)

    def test_history_over_total_limit_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            ChatRequest(
                question="Continue.",
                history=[
                    {"role": "assistant", "content": "x" * (MAX_CHAT_HISTORY_CHARS + 1)}
                ],
            )


if __name__ == "__main__":
    unittest.main()
