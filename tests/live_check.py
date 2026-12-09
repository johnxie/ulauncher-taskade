"""Live check against the Taskade API. It is not a unit test and it makes real calls.

It creates a scratch project in the workspace TASKADE_SPACE_ID, drives the extension through the
same listeners that Ulauncher calls, and archives the project at the end.

    TASKADE_TOKEN=... TASKADE_SPACE_ID=... python3 tests/live_check.py

The token stays in the environment. The script prints no token.
"""

import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import ulauncher_stubs  # noqa: E402

ulauncher_stubs.install()

import main  # noqa: E402
import taskade_client  # noqa: E402

GAP_SECONDS = 7  # at most about 8 calls a minute, far under the limit of 40
_last = [0.0]


def paced_open(request, timeout=None):
    wait = _last[0] + GAP_SECONDS - time.time()
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    print("  call", request.full_url.rsplit("/", 1)[-1])
    return urllib.request.urlopen(request, timeout=timeout)


def main_check():
    token = os.environ["TASKADE_TOKEN"]
    space_id = os.environ["TASKADE_SPACE_ID"]
    client = taskade_client.TaskadeClient(token, opener=paced_open)
    project = client.call("createProject", {"spaceId": space_id, "contentType": "text/markdown", "content": "# Ulauncher test"})
    project_id = project["item"]["id"]
    print("created the scratch project")
    try:
        extension = main.TaskadeExtension()
        extension.preferences = {"taskade_kw": "tsk", "taskade_token": token, "project_id": project_id}
        extension.client = lambda: taskade_client.TaskadeClient(token, opener=paced_open)
        on_query = extension.listeners[ulauncher_stubs.KeywordQueryEvent].on_event
        on_enter = extension.listeners[ulauncher_stubs.ItemEnterEvent].on_event

        def names(action):
            return [item.name for item in action.result_list]

        items = on_query(ulauncher_stubs.KeywordQueryEvent(""), extension).result_list
        print("1. tsk ->", [i.name for i in items])
        assert [i.name for i in items] == ["No open tasks"]

        items = on_query(ulauncher_stubs.KeywordQueryEvent("Call the venue"), extension).result_list
        print("2. tsk Call the venue ->", [i.name for i in items])
        assert items[0].name == "Add task: Call the venue"

        result = on_enter(ulauncher_stubs.ItemEnterEvent(items[0].on_enter.data), extension)
        print("3. Enter on Add ->", names(result))
        assert names(result) == ["Added: Call the venue"]

        items = on_query(ulauncher_stubs.KeywordQueryEvent("venue"), extension).result_list
        print("4. tsk venue ->", [i.name for i in items])
        assert [i.name for i in items] == ["Add task: venue", "Call the venue"]
        assert items[1].on_enter.url == "https://www.taskade.com/d/" + project_id

        result = on_enter(ulauncher_stubs.ItemEnterEvent(items[1].on_alt_enter.data), extension)
        print("5. Alt+Enter on the task ->", names(result))
        assert names(result) == ["Completed: Call the venue"]

        items = on_query(ulauncher_stubs.KeywordQueryEvent(""), extension).result_list
        print("6. tsk (after complete) ->", [i.name for i in items])
        assert [i.name for i in items] == ["No open tasks"]

        extension.preferences["project_id"] = ""
        items = on_query(ulauncher_stubs.KeywordQueryEvent(""), extension).result_list
        print("7. tsk with no project id ->", len(items) - 1, "recent projects, first item:", items[0].name)
        assert items[0].name == "Set a project id in the extension preferences"

        extension.preferences["project_id"] = project_id
        extension.forget(project_id)
        extension.client = lambda: taskade_client.TaskadeClient("not-a-token", opener=paced_open)
        items = on_query(ulauncher_stubs.KeywordQueryEvent(""), extension).result_list
        print("8. tsk with a wrong token ->", [i.name for i in items])
        assert [i.name for i in items] == ["Taskade refused the token"]
    finally:
        client.call("archiveProject", {"projectId": project_id})
        print("archived the scratch project")
    print("live check: all steps passed")


if __name__ == "__main__":
    main_check()
