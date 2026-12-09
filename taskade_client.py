"""A small client for the Taskade Action API v2. It uses the standard library only."""

import json
import urllib.error
import urllib.parse
import urllib.request

API_URL = "https://www.taskade.com/api/v2"
APP_URL = "https://www.taskade.com"
TOKEN_URL = "https://www.taskade.com/settings/api"
USER_AGENT = "ulauncher-taskade/0.1.0"


class TaskadeError(Exception):
    """A refused or failed call. `status` is the HTTP status, if any."""

    def __init__(self, message, status=None, retry_after=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def _read_json(raw):
    try:
        return json.loads(raw.decode("utf-8") or "{}")
    except ValueError:
        return {}


class TaskadeClient:
    def __init__(self, token, api_url=API_URL, opener=None, timeout=15):
        self.token = (token or "").strip()
        self.api_url = api_url.rstrip("/")
        self.timeout = timeout
        self._open = opener or urllib.request.urlopen

    def call(self, operation, body):
        request = urllib.request.Request(
            "%s/%s" % (self.api_url, operation),
            data=json.dumps(body).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": "Bearer " + self.token,
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": USER_AGENT,
            },
        )
        try:
            with self._open(request, timeout=self.timeout) as response:
                payload = _read_json(response.read())
        except urllib.error.HTTPError as error:
            payload = _read_json(error.read())
            raise TaskadeError(
                payload.get("message") or "Taskade answered HTTP %s" % error.code,
                status=error.code,
                retry_after=error.headers.get("Retry-After") if error.headers else None,
            )
        except urllib.error.URLError as error:
            raise TaskadeError("Cannot reach Taskade: %s" % error.reason)
        if payload.get("ok") is not True:
            raise TaskadeError(payload.get("message") or "Taskade returned an error")
        return payload

    def list_recent_projects(self):
        """The projects that the user opened last, as {id, name}."""
        return self.call("listMyProjects", {})["items"]

    def list_open_tasks(self, project_id, limit=1000):
        """The open tasks of a project, in outline order, as {id, text, parentId}."""
        body = {"projectId": project_id, "completed": False, "limit": limit}
        items = self.call("listTasks", body)["items"]
        # The first node of a project holds the project title and has no parentId.
        return [task for task in items if task.get("parentId")]

    def create_task(self, project_id, text):
        """Add one task at the top of the project."""
        task = {"contentType": "text/markdown", "content": text, "taskId": None, "placement": "afterbegin"}
        return self.call("createTask", {"projectId": project_id, "tasks": [task]})["items"][0]

    def complete_task(self, project_id, task_id):
        """Mark a task complete. A task with a repeat rule moves its due date and reports `recurred`."""
        return self.call("completeTask", {"projectId": project_id, "taskId": task_id})["item"]


def project_url(project_id):
    return "%s/d/%s" % (APP_URL, urllib.parse.quote(project_id, safe=""))
