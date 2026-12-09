"""Stand-ins for the Ulauncher 5 extension API (API version 2), so that the tests run without Ulauncher and GTK.

The class names and the constructor arguments follow Ulauncher 5.16.3.
"""

import sys
import types


class BaseAction:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs


class ExtensionResultItem:
    def __init__(self, icon=None, name="", description="", highlightable=True, on_enter=None, on_alt_enter=None):
        if on_enter is not None and not isinstance(on_enter, BaseAction):
            raise TypeError("Incorrect type of on_enter argument")
        self.icon = icon
        self.name = name
        self.description = description
        self.on_enter = on_enter
        self.on_alt_enter = on_alt_enter


class Extension:
    def __init__(self):
        self.preferences = {}
        self.listeners = {}

    def subscribe(self, event_type, listener):
        self.listeners[event_type] = listener

    def run(self):
        raise RuntimeError("not available in tests")


class EventListener:
    pass


class KeywordQueryEvent:
    def __init__(self, argument):
        self._argument = argument

    def get_argument(self):
        return self._argument


class ItemEnterEvent:
    def __init__(self, data):
        self._data = data

    def get_data(self):
        return self._data


def _action(name, fields):
    def __init__(self, *args, **kwargs):
        BaseAction.__init__(self, *args, **kwargs)
        for index, field in enumerate(fields):
            setattr(self, field, args[index] if index < len(args) else kwargs.get(field))

    return type(name, (BaseAction,), {"__init__": __init__})


ACTIONS = {
    "CopyToClipboardAction": ["text"],
    "DoNothingAction": [],
    "ExtensionCustomAction": ["data", "keep_app_open"],
    "HideWindowAction": [],
    "OpenUrlAction": ["url"],
    "RenderResultListAction": ["result_list"],
}


def install():
    def module(name, **attrs):
        mod = types.ModuleType(name)
        mod.__dict__.update(attrs)
        sys.modules[name] = mod
        return mod

    for name in ["ulauncher", "ulauncher.api", "ulauncher.api.client", "ulauncher.api.shared",
                 "ulauncher.api.shared.action", "ulauncher.api.shared.item"]:
        module(name)
    module("ulauncher.api.client.Extension", Extension=Extension)
    module("ulauncher.api.client.EventListener", EventListener=EventListener)
    module("ulauncher.api.shared.event", KeywordQueryEvent=KeywordQueryEvent, ItemEnterEvent=ItemEnterEvent)
    module("ulauncher.api.shared.item.ExtensionResultItem", ExtensionResultItem=ExtensionResultItem)
    module("ulauncher.api.shared.action.BaseAction", BaseAction=BaseAction)
    for name, fields in ACTIONS.items():
        module("ulauncher.api.shared.action." + name, **{name: _action(name, fields)})
