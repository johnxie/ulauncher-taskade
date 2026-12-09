import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import ulauncher_stubs  # noqa: E402

ulauncher_stubs.install()

import main  # noqa: E402
from taskade_client import TaskadeError  # noqa: E402


class FakeClient:
    def __init__(self, tasks=None, projects=None, error=None, recurred=False):
        self.tasks = tasks or []
        self.projects = projects or []
        self.error = error
        self.recurred = recurred
        self.calls = []

    def _maybe_fail(self):
        if self.error is not None:
            raise self.error

    def list_recent_projects(self):
        self.calls.append(("listMyProjects",))
        self._maybe_fail()
        return self.projects

    def list_open_tasks(self, project_id):
        self.calls.append(("listTasks", project_id))
        self._maybe_fail()
        return self.tasks

    def create_task(self, project_id, text):
        self.calls.append(("createTask", project_id, text))
        self._maybe_fail()
        return {"id": "new"}

    def complete_task(self, project_id, task_id):
        self.calls.append(("completeTask", project_id, task_id))
        self._maybe_fail()
        return {"id": task_id, "completed": not self.recurred, "recurred": self.recurred}


def make_extension(client, **prefs):
    extension = main.TaskadeExtension()
    extension.preferences = dict({"taskade_kw": "tsk", "taskade_token": "token-1", "project_id": "p1"}, **prefs)
    extension.client = lambda: client
    return extension


def query(extension, text):
    listener = extension.listeners[ulauncher_stubs.KeywordQueryEvent]
    return listener.on_event(ulauncher_stubs.KeywordQueryEvent(text), extension).result_list


def enter(extension, data):
    listener = extension.listeners[ulauncher_stubs.ItemEnterEvent]
    return listener.on_event(ulauncher_stubs.ItemEnterEvent(data), extension).result_list


TASKS = [
    {"id": "a", "text": "Book the venue", "parentId": "root", "completed": False},
    {"id": "b", "text": "Send the invites", "parentId": "root", "completed": False},
]


class QueryTest(unittest.TestCase):
    def test_no_token_asks_for_one(self):
        client = FakeClient()
        items = query(make_extension(client, taskade_token=" "), "")
        self.assertEqual(items[0].name, "Add your Taskade API token")
        self.assertEqual(items[0].on_enter.url, "https://www.taskade.com/settings/api")
        self.assertEqual(client.calls, [])

    def test_no_project_lists_recent_projects(self):
        client = FakeClient(projects=[{"id": "p1", "name": "Launch plan"}, {"id": "p2", "name": "Hiring"}])
        items = query(make_extension(client, project_id=""), "hir")
        self.assertEqual(items[0].name, "Set a project id in the extension preferences")
        self.assertEqual([i.name for i in items[1:]], ["Hiring"])
        self.assertEqual(items[1].on_enter.text, "p2")

    def test_empty_query_lists_open_tasks(self):
        items = query(make_extension(FakeClient(tasks=TASKS)), "")
        self.assertEqual([i.name for i in items], ["Book the venue", "Send the invites"])
        self.assertEqual(items[0].on_enter.url, "https://www.taskade.com/d/p1")
        self.assertEqual(items[0].on_alt_enter.data, {"action": "complete", "taskId": "a", "text": "Book the venue"})

    def test_query_offers_add_and_filters(self):
        items = query(make_extension(FakeClient(tasks=TASKS)), "venue")
        self.assertEqual([i.name for i in items], ["Add task: venue", "Book the venue"])
        self.assertEqual(items[0].on_enter.data, {"action": "add", "text": "venue"})
        self.assertTrue(items[0].on_enter.keep_app_open)

    def test_no_tasks(self):
        items = query(make_extension(FakeClient(tasks=[])), "")
        self.assertEqual(items[0].name, "No open tasks")

    def test_task_list_is_cached(self):
        client = FakeClient(tasks=TASKS)
        extension = make_extension(client)
        query(extension, "")
        query(extension, "send")
        self.assertEqual(client.calls, [("listTasks", "p1")])

    def test_errors_become_one_item(self):
        cases = [
            (TaskadeError("Unauthorized", status=401), "Taskade refused the token"),
            (TaskadeError("Not found", status=404), "Taskade found no such project"),
            (TaskadeError("Slow down", status=429, retry_after="12"), "Too many requests"),
            (TaskadeError("Cannot reach Taskade: offline"), "Taskade error"),
        ]
        for error, name in cases:
            items = query(make_extension(FakeClient(error=error)), "")
            self.assertEqual([i.name for i in items], [name])
        items = query(make_extension(FakeClient(error=TaskadeError("x", status=429, retry_after="12"))), "")
        self.assertEqual(items[0].description, "Try again in 12 seconds.")


class EnterTest(unittest.TestCase):
    def test_add_creates_task_and_clears_cache(self):
        client = FakeClient(tasks=TASKS)
        extension = make_extension(client)
        query(extension, "")
        items = enter(extension, {"action": "add", "text": "Order flowers"})
        self.assertEqual(items[0].name, "Added: Order flowers")
        self.assertEqual(items[0].on_enter.url, "https://www.taskade.com/d/p1")
        query(extension, "")
        self.assertEqual(client.calls, [("listTasks", "p1"), ("createTask", "p1", "Order flowers"), ("listTasks", "p1")])

    def test_complete(self):
        client = FakeClient()
        items = enter(make_extension(client), {"action": "complete", "taskId": "a", "text": "Book the venue"})
        self.assertEqual(items[0].name, "Completed: Book the venue")
        self.assertEqual(client.calls, [("completeTask", "p1", "a")])

    def test_complete_a_repeating_task(self):
        items = enter(make_extension(FakeClient(recurred=True)), {"action": "complete", "taskId": "a", "text": "Water plants"})
        self.assertEqual(items[0].name, "Moved to the next date: Water plants")

    def test_enter_error(self):
        items = enter(make_extension(FakeClient(error=TaskadeError("Unauthorized", status=401))), {"action": "add", "text": "x"})
        self.assertEqual(items[0].name, "Taskade refused the token")


if __name__ == "__main__":
    unittest.main()
