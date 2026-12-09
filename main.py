"""Ulauncher extension for Taskade: search the open tasks of a project, add a task, complete a task."""

import time

from ulauncher.api.client.EventListener import EventListener
from ulauncher.api.client.Extension import Extension
from ulauncher.api.shared.action.CopyToClipboardAction import CopyToClipboardAction
from ulauncher.api.shared.action.DoNothingAction import DoNothingAction
from ulauncher.api.shared.action.ExtensionCustomAction import ExtensionCustomAction
from ulauncher.api.shared.action.OpenUrlAction import OpenUrlAction
from ulauncher.api.shared.action.RenderResultListAction import RenderResultListAction
from ulauncher.api.shared.event import ItemEnterEvent, KeywordQueryEvent
from ulauncher.api.shared.item.ExtensionResultItem import ExtensionResultItem

from taskade_client import TOKEN_URL, TaskadeClient, TaskadeError, project_url

ICON = "images/icon.png"
CACHE_SECONDS = 60
MAX_ITEMS = 8


def _item(name, description="", on_enter=None, on_alt_enter=None):
    return ExtensionResultItem(
        icon=ICON,
        name=name,
        description=description,
        on_enter=on_enter or DoNothingAction(),
        on_alt_enter=on_alt_enter,
    )


def error_item(error):
    if error.status in (401, 403):
        return _item("Taskade refused the token", "Check the API token in the extension preferences.", OpenUrlAction(TOKEN_URL))
    if error.status == 404:
        return _item("Taskade found no such project", "Check the project id in the extension preferences.")
    if error.status == 429:
        return _item("Too many requests", "Try again in %s seconds." % (error.retry_after or 60))
    return _item("Taskade error", str(error))


def project_items(projects, query):
    """Without a project id, list the recent projects. Enter copies the id of a project."""
    needle = query.lower()
    items = [_item("Set a project id in the extension preferences", "Enter on a project below copies its id.")]
    for project in [p for p in projects if needle in (p.get("name") or "").lower()][:MAX_ITEMS]:
        items.append(
            _item(project.get("name") or project["id"], "Enter: copy the project id %s" % project["id"], CopyToClipboardAction(project["id"]))
        )
    return items


def query_items(extension, query):
    if not extension.setting("taskade_token"):
        return [
            _item(
                "Add your Taskade API token",
                "Create a token in Taskade under Settings > API, then paste it in the extension preferences.",
                OpenUrlAction(TOKEN_URL),
            )
        ]
    project_id = extension.setting("project_id")
    try:
        if not project_id:
            return project_items(extension.client().list_recent_projects(), query)
        tasks = extension.open_tasks(project_id)
    except TaskadeError as error:
        return [error_item(error)]

    items = []
    if query:
        items.append(
            _item(
                "Add task: %s" % query,
                "Enter: add it at the top of the project.",
                ExtensionCustomAction({"action": "add", "text": query}, keep_app_open=True),
            )
        )
    needle = query.lower()
    for task in [t for t in tasks if needle in t.get("text", "").lower()][:MAX_ITEMS]:
        items.append(
            _item(
                task.get("text") or "(empty task)",
                "Enter: open the project. Alt+Enter: complete the task.",
                OpenUrlAction(project_url(project_id)),
                ExtensionCustomAction({"action": "complete", "taskId": task["id"], "text": task.get("text", "")}, keep_app_open=True),
            )
        )
    if not items:
        items.append(_item("No open tasks", "Type a task to add it."))
    return items


def enter_items(extension, data):
    project_id = extension.setting("project_id")
    open_project = OpenUrlAction(project_url(project_id))
    try:
        if data.get("action") == "add":
            extension.client().create_task(project_id, data["text"])
            extension.forget(project_id)
            return [_item("Added: %s" % data["text"], "Enter: open the project.", open_project)]
        if data.get("action") == "complete":
            result = extension.client().complete_task(project_id, data["taskId"])
            extension.forget(project_id)
            if result.get("recurred"):
                return [_item("Moved to the next date: %s" % data["text"], "The task repeats. Enter: open the project.", open_project)]
            return [_item("Completed: %s" % data["text"], "Enter: open the project.", open_project)]
    except TaskadeError as error:
        return [error_item(error)]
    return [_item("Unknown action")]


class KeywordQueryListener(EventListener):
    def on_event(self, event, extension):
        return RenderResultListAction(query_items(extension, (event.get_argument() or "").strip()))


class ItemEnterListener(EventListener):
    def on_event(self, event, extension):
        return RenderResultListAction(enter_items(extension, event.get_data() or {}))


class TaskadeExtension(Extension):
    def __init__(self):
        super().__init__()
        self._cache = {}
        self.subscribe(KeywordQueryEvent, KeywordQueryListener())
        self.subscribe(ItemEnterEvent, ItemEnterListener())

    def setting(self, key):
        return (self.preferences.get(key) or "").strip()

    def client(self):
        return TaskadeClient(self.setting("taskade_token"))

    def open_tasks(self, project_id):
        """The open tasks of a project. The list stays in memory for CACHE_SECONDS."""
        now = time.time()
        hit = self._cache.get(project_id)
        if hit is not None and now - hit[0] < CACHE_SECONDS:
            return hit[1]
        tasks = self.client().list_open_tasks(project_id)
        self._cache[project_id] = (now, tasks)
        return tasks

    def forget(self, project_id):
        self._cache.pop(project_id, None)


if __name__ == "__main__":
    TaskadeExtension().run()
