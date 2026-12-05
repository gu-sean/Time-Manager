"""오류는 화면에 한국어 안내만 (서버 원문·상태 코드는 로그에만), 대화용이 아닌 모델 거르기."""

import http.server
import json
import threading

import pytest

from time_manager import ai

KEY = "AQ.secret-test-key-123456"
GEMINI_404 = [{"error": {"code": 404, "status": "NOT_FOUND", "message":
                         "This model models/gemini-2.5-flash is no longer available to new users. "
                         f"Please update your code to use models/gemini-3.5-flash-lite. key={KEY}"}}]


@pytest.fixture
def server():
    """요청 경로에 따라 정해진 상태와 본문을 돌려주는 로컬 서버."""
    replies = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def _reply(self):
            status, body = replies[self.path]
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._reply()

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self._reply()

        def log_message(self, *args):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}/v1", replies
    httpd.shutdown()
    httpd.server_close()


def _complete(base):
    return ai.complete_openai_compatible(base_url=base, model="models/gemini-2.5-flash", api_key=KEY, system="s", user="u")


def test_a_missing_model_tells_the_user_what_to_do(server, caplog):
    base, replies = server
    replies["/v1/chat/completions"] = (404, GEMINI_404)  # Gemini 는 목록으로 감싸 보냄
    with caplog.at_level("WARNING", logger="time_manager.ai"), pytest.raises(ai.AIError) as error:
        _complete(base)
    message = str(error.value)
    assert message.startswith("선택한 모델을 쓸 수 없거나") and "모델 목록 불러오기" in message
    assert "no longer available" not in message and "404" not in message
    # 원인은 로그에 남아 진단할 수 있음 (키는 가림)
    assert "no longer available to new users" in caplog.text and "404" in caplog.text
    assert KEY not in message + caplog.text and "***" in caplog.text


@pytest.mark.parametrize("status,expected", [
    (401, "서버가 인증을 거부했어요. API 키를 확인하세요."), (403, "서버가 인증을 거부했어요. API 키를 확인하세요."),
    (429, "요청 한도를 초과했거나 사용 가능한 크레딧이 없어요. 잠시 후 다시 시도하세요."),
    (500, "AI 서버에 문제가 생겼어요. 잠시 후 다시 시도하세요."), (503, "AI 서버에 문제가 생겼어요. 잠시 후 다시 시도하세요."),
])
def test_errors_are_plain_korean(server, status, expected):
    base, replies = server
    replies["/v1/chat/completions"] = (status, {"error": {"message": "quota exceeded for project 1234"}})
    with pytest.raises(ai.AIError) as error:
        _complete(base)
    assert str(error.value) == expected


def test_an_error_without_a_readable_body_has_the_same_message(server):
    base, replies = server
    replies["/v1/chat/completions"] = (404, "not json at all")
    with pytest.raises(ai.AIError) as error:
        _complete(base)
    assert str(error.value).startswith("선택한 모델을 쓸 수 없거나")


GEMINI_IDS = [
    "models/aqa", "models/gemini-2.5-flash", "models/gemini-2.5-flash-image", "models/gemini-2.5-flash-preview-tts",
    "models/gemini-3.1-flash-lite", "models/gemini-embedding-001", "models/gemini-2.5-flash-native-audio-latest",
    "models/gemini-live-2.5-flash", "models/imagen-4.0-generate-001", "models/veo-3.0-generate-001",
    "models/gemini-2.5-computer-use-preview", "models/gemini-robotics-er-1.5-preview", "models/gemini-flash-latest",
    "models/lyria-3.5", "models/nano-banana-pro-preview", "models/gemini-nano-banana-2.1", "models/genie-4",
]
OPENAI_IDS = ["gpt-4o", "gpt-4o-mini-tts", "whisper-1", "dall-e-3", "text-embedding-3-small", "omni-moderation-latest",
              "gpt-4o-transcribe", "gpt-image-1", "o3"]


def test_only_chat_models_are_listed():
    assert ai.chat_models(GEMINI_IDS) == [
        "models/gemini-2.5-flash", "models/gemini-3.1-flash-lite", "models/gemini-flash-latest"]
    assert ai.chat_models(OPENAI_IDS) == ["gpt-4o", "o3"]
    assert ai.chat_models(["llama3.1:8b", "nomic-embed-text", "qwen2.5:7b"]) == ["llama3.1:8b", "qwen2.5:7b"]
    # 이름에 우연히 같은 글자가 있어도 남김
    assert ai.chat_models(["deliver-7b", "olive-chat"]) == ["deliver-7b", "olive-chat"]


def test_when_every_name_looks_unusual_the_list_is_kept():
    assert ai.chat_models(["custom-image-tuned"]) == ["custom-image-tuned"]


def test_the_model_list_from_the_server_is_filtered(server):
    base, replies = server
    replies["/v1/models"] = (200, {"data": [{"id": model} for model in GEMINI_IDS]})
    assert ai.list_models(service_id="custom", base_url=base, api_key=KEY) == [
        "models/gemini-2.5-flash", "models/gemini-3.1-flash-lite", "models/gemini-flash-latest"]


def test_a_broken_credential_store_is_logged_once(monkeypatch, caplog):
    """자격 증명 관리자를 못 쓰면 설정을 열 때마다 서비스 수만큼 같은 경고가 쌓였음 → 종류마다 한 번."""
    import logging
    import sys
    import types

    from time_manager import ai

    class Broken(Exception):
        pass

    def fail(*_args):
        raise Broken()

    monkeypatch.setitem(sys.modules, "keyring", types.SimpleNamespace(get_password=fail))
    monkeypatch.setattr(ai.AIKeyStore, "_read_failures_logged", set())
    store = ai.AIKeyStore()
    with caplog.at_level(logging.WARNING, logger="time_manager.ai"):
        assert [store.get(f"account-{n}") for n in range(5)] == [""] * 5

    assert len([r for r in caplog.records if "AI key read failed" in r.getMessage()]) == 1
