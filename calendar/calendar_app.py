#!/usr/bin/python3
import datetime
import os
import sys
from setproctitle import setproctitle
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, Gio, GLib
from xapp.util import l10n

_ = l10n("clockenstein")

from main_window import MainWindow


def _activate(application):
    windows = application.get_windows()
    if windows:
        windows[0].present()
        return

    css_provider = Gtk.CssProvider()
    css_path = os.path.join(os.path.dirname(__file__), "style.css")
    if os.path.exists(css_path):
        css_provider.load_from_path(css_path)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    window = MainWindow()
    application.add_window(window)
    window.show_all()


def _parse_arguments(arguments):
    """Return the requested date, event key and new event flag."""
    date = event = None
    new_event = False
    index = 0
    while index < len(arguments):
        option, separator, value = arguments[index].partition("=")
        index += 1
        if option == "--new-event":
            new_event = True
        elif option in ("--date", "--event"):
            if not separator:
                if index >= len(arguments):
                    raise ValueError(f"The {option} option requires a value.")
                value = arguments[index]
                index += 1
            if option == "--event":
                event = value
            else:
                try:
                    date = datetime.date.fromisoformat(value)
                except ValueError:
                    raise ValueError(f"Invalid date: {value}") from None
    return date, event, new_event


def _command_line(application, command_line):
    arguments = [arg.decode() if isinstance(arg, bytes) else arg
                 for arg in command_line.get_arguments()]
    try:
        date, event, new_event = _parse_arguments(arguments[1:])
    except ValueError as error:
        command_line.printerr_literal(f"{error}\n")
        return 2

    application.activate()
    window = application.get_windows()[0]
    if date is not None:
        window.focus_date(date)
    window.present()
    # The event dialog blocks, so open it once this command line is handled.
    if event is not None:
        GLib.idle_add(window.open_event, event, date)
    elif new_event:
        GLib.idle_add(window.open_new_event, date)
    return 0


def main():
    setproctitle("clockenstein-calendar")
    GLib.set_prgname("org.x.clockenstein.Calendar")
    GLib.set_application_name(_("Calendar"))
    application = Gtk.Application(
        application_id="org.x.clockenstein.Calendar",
        flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE,
    )
    application.connect("activate", _activate)
    application.connect("command-line", _command_line)
    return application.run(sys.argv)


if __name__ == "__main__":
    main()
