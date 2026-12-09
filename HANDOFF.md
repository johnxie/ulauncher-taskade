# Handoff: Taskade extension for Ulauncher

Status on 2026-12-09: the code is complete, the unit tests pass, and the live check passed against the Taskade API. Nothing is published. This repository is private. A person must do the steps below.

## What the store needs

The Ulauncher extension site (https://ext.ulauncher.io) lists an extension from a public GitHub repository. The site backend (`Ulauncher/ext-api.ulauncher.io`, `ext_api/github.py` and `ext_api/server.py`) checks these items:

- `manifest.json` and `versions.json` on the default branch. This repository has both, and its default branch is `master`.
- A manifest with an API version, a name, a description and a developer name.
- At least 1 screenshot and at most 5. The screenshots are uploaded on the site.

The site and its backend show no review step and no rule about AI tools. A sign-in with GitHub is the only gate.

## Steps for the person who publishes

1. Read `main.py` and `taskade_client.py`. Together they have about 240 lines.
2. Decide the owner. Option A: make `johnxie/ulauncher-taskade` public. Option B: move it to the `taskade` organization, then make it public. The store keeps the GitHub URL, so pick the final owner before step 5.
3. Install Ulauncher 5 on a Linux desktop. Ulauncher has no macOS build. In Ulauncher, open Preferences, then Extensions, then "Add extension", and paste the repository URL. A private repository does not install, so do step 2 first.
4. Set the API token and a project id. Type `tsk`, `tsk <text>`, press Enter on "Add task", and press Alt+Enter on a task. Take 1 to 3 screenshots of the result list.
5. Sign in at https://ext.ulauncher.io with GitHub. Add the extension with the repository URL and the screenshots.

## What was tested

Unit tests: `python3 -m unittest discover -s tests` ran 18 tests, all passed. They use stand-ins for the Ulauncher 5.16.3 API classes (`tests/ulauncher_stubs.py`).

Live check: `tests/live_check.py` drove the same listeners that Ulauncher calls, with the real client, against `https://www.taskade.com/api/v2`, with a test account. It made a scratch project and archived it at the end.

| Step | Result |
|---|---|
| `tsk` on an empty project | "No open tasks" (`listTasks` 200) |
| `tsk Call the venue` | "Add task: Call the venue" (no call, the list came from the cache) |
| Enter on "Add task" | "Added: Call the venue" (`createTask` 200) |
| `tsk venue` | "Add task: venue", "Call the venue" (`listTasks` 200) |
| Alt+Enter on the task | "Completed: Call the venue" (`completeTask` 200) |
| `tsk` after the complete | "No open tasks" (`listTasks` 200) |
| `tsk` with no project id | The setup item and the recent projects (`listMyProjects` 200) |
| `tsk` with a wrong token | "Taskade refused the token" (`listTasks` 401) |

Not tested: a run inside Ulauncher itself. The test machine was macOS, and Ulauncher runs on Linux only.

## Choices to review

- New tasks go to the top of the project (`placement: "afterbegin"`). Change it in `create_task` in `taskade_client.py` if the end of the project is better.
- Task text is sent as Markdown, so `*word*` becomes italic in Taskade.
- The extension reads one project. A search across all projects needs one `listTasks` call for each project, and the API allows 40 calls a minute.
- `developer_name` in `manifest.json` is "Taskade", and `LICENSE` names Taskade. Change both if the extension ships under a person's name.
