# Taskade for Ulauncher

A [Ulauncher](https://ulauncher.io) extension for [Taskade](https://www.taskade.com). Search the open tasks of a Taskade project, add a task, and mark a task complete from the launcher.

Taskade is an AI-native workspace where Taskade Genesis turns one prompt into a live, hosted app with AI agents and automations.

## Screenshots

![tsk lists the open tasks of the project](images/screenshots/1-open-tasks.png)

![tsk venue offers to add the task and lists the tasks that match](images/screenshots/2-search-and-add.png)

![Alt+Enter on a task completes it](images/screenshots/3-complete-task.png)

![With no project id, tsk lists your recent projects](images/screenshots/4-pick-project.png)

We rendered these images from the result items that the extension code returns, with placeholder tasks and projects. They are not captures of a live Ulauncher window.

## Install

1. Open Ulauncher Preferences, then Extensions, then "Add extension".
2. Paste the URL of this repository.
3. Open the extension preferences and paste your Taskade API token. Create the token in Taskade under Settings > API (https://www.taskade.com/settings/api).
4. Optional: paste a project id. The id is the last part of the project URL, `https://www.taskade.com/d/<project id>`.

The extension needs Ulauncher 5 (extension API version 2). It uses the Python standard library only.

## Use

The default keyword is `tsk`.

| You type | You get |
|---|---|
| `tsk` | The open tasks of the project |
| `tsk venue` | "Add task: venue", then the open tasks whose text contains "venue" |

| Key | On a task | On "Add task" |
|---|---|---|
| Enter | Opens the project in the browser | Adds the task at the top of the project |
| Alt+Enter | Marks the task complete | |

With no project id in the preferences, `tsk` lists your recent projects. Press Enter on a project to copy its id, then paste the id in the preferences.

A task with a repeat rule does not close. Taskade moves its due date to the next date, and the extension says so.

## Taskade API calls

The extension calls the Taskade Action API v2 (`https://www.taskade.com/api/v2`, OpenAPI at https://www.taskade.com/api/documentation/v2/json) with `Authorization: Bearer <token>`:

| Call | When |
|---|---|
| `POST /listTasks` with `completed: false` | `tsk`, at most once a minute for each project, and again after an add or a complete |
| `POST /createTask` | Enter on "Add task" |
| `POST /completeTask` | Alt+Enter on a task |
| `POST /listMyProjects` | `tsk` with no project id |

The extension keeps the task list in memory for 60 seconds, so a search while you type makes no new call. The API allows 40 requests per 60 seconds for each IP address. The list shows the first 1000 open tasks of the project.

The token stays in the Ulauncher preferences on your computer. The extension sends it only to `https://www.taskade.com`.

## Development

```bash
python3 -m unittest discover -s tests
```

The unit tests use stand-ins for the Ulauncher API (`tests/ulauncher_stubs.py`) and make no network calls.

`tests/live_check.py` runs the same listeners against the live API. It makes a scratch project, adds a task, completes it, and archives the project:

```bash
TASKADE_TOKEN=... TASKADE_SPACE_ID=... python3 tests/live_check.py
```

## License

MIT
