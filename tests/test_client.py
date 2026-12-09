import io
import json
import os
import sys
import unittest
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from taskade_client import TaskadeClient, TaskadeError, project_url  # noqa: E402


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class FakeOpener:
    """Records each request and answers from a list of (status, payload, headers)."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.requests = []

    def __call__(self, request, timeout=None):
        self.requests.append(request)
        status, payload, headers = self.answers.pop(0)
        body = json.dumps(payload).encode("utf-8")
        if status >= 400:
            raise urllib.error.HTTPError(request.full_url, status, "error", headers or {}, io.BytesIO(body))
        return FakeResponse(body)

    def body(self, index=-1):
        return json.loads(self.requests[index].data.decode("utf-8"))


class ClientTest(unittest.TestCase):
    def test_request_shape(self):
        opener = FakeOpener((200, {"ok": True, "items": []}, None))
        TaskadeClient(" token-1 ", opener=opener).list_recent_projects()
        request = opener.requests[0]
        self.assertEqual(request.full_url, "https://www.taskade.com/api/v2/listMyProjects")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer token-1")
        self.assertEqual(request.get_header("Content-type"), "application/json")
        self.assertEqual(opener.body(), {})

    def test_open_tasks_drop_the_project_root(self):
        items = [
            {"id": "root", "text": "My project", "completed": False},
            {"id": "a", "text": "Write the brief", "parentId": "root", "completed": False},
            {"id": "b", "text": "Send it", "parentId": "a", "completed": False},
        ]
        opener = FakeOpener((200, {"ok": True, "items": items}, None))
        tasks = TaskadeClient("t", opener=opener).list_open_tasks("p1")
        self.assertEqual([t["id"] for t in tasks], ["a", "b"])
        self.assertEqual(opener.body(), {"projectId": "p1", "completed": False, "limit": 1000})

    def test_create_task_body(self):
        opener = FakeOpener((200, {"ok": True, "items": [{"id": "n1"}]}, None))
        task = TaskadeClient("t", opener=opener).create_task("p1", "Call the venue")
        self.assertEqual(task, {"id": "n1"})
        self.assertEqual(
            opener.body(),
            {"projectId": "p1", "tasks": [{"contentType": "text/markdown", "content": "Call the venue", "taskId": None, "placement": "afterbegin"}]},
        )

    def test_complete_task(self):
        opener = FakeOpener((200, {"ok": True, "item": {"id": "a", "completed": True, "recurred": False}}, None))
        item = TaskadeClient("t", opener=opener).complete_task("p1", "a")
        self.assertFalse(item["recurred"])
        self.assertEqual(opener.requests[0].full_url, "https://www.taskade.com/api/v2/completeTask")
        self.assertEqual(opener.body(), {"projectId": "p1", "taskId": "a"})

    def test_http_error_keeps_status_message_and_retry_after(self):
        opener = FakeOpener((429, {"ok": False, "code": "TOO_MANY_REQUESTS", "message": "Slow down"}, {"Retry-After": "12"}))
        with self.assertRaises(TaskadeError) as caught:
            TaskadeClient("t", opener=opener).list_recent_projects()
        self.assertEqual(caught.exception.status, 429)
        self.assertEqual(caught.exception.retry_after, "12")
        self.assertEqual(str(caught.exception), "Slow down")

    def test_ok_false_is_an_error(self):
        opener = FakeOpener((200, {"ok": False, "message": "No access"}, None))
        with self.assertRaises(TaskadeError) as caught:
            TaskadeClient("t", opener=opener).list_open_tasks("p1")
        self.assertIsNone(caught.exception.status)
        self.assertEqual(str(caught.exception), "No access")

    def test_project_url(self):
        self.assertEqual(project_url("abc123"), "https://www.taskade.com/d/abc123")
        self.assertEqual(project_url("a/b"), "https://www.taskade.com/d/a%2Fb")


if __name__ == "__main__":
    unittest.main()
