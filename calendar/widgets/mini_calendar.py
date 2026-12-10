import calendar
import datetime

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
from xapp.util import l10n

_ = l10n("clockenstein")

from clockenstein.formatting import capitalize_first, ordered_weekday_names, start_of_week
from clockenstein.drawing import draw_circle
from clockenstein.misc import get_event_last_day
from store import DEFAULT_COLOR


class MiniCalendar(Gtk.Box):
    def __init__(self, date, on_date_selected, first_weekday=0, show_week_numbers=False):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.get_style_context().add_class("clockenstein-mini-calendar")
        self.date = date
        self.on_date_selected = on_date_selected
        self.first_weekday = first_weekday
        self.show_week_numbers = show_week_numbers
        self.events = []
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT,
                               transition_duration=120)
        self.stack.set_vhomogeneous(False)
        calendar_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.month_button = Gtk.Button()
        self.month_button.set_relief(Gtk.ReliefStyle.NONE)
        self.month_label = Gtk.Label(xalign=0)
        self.month_button.add(self.month_label)
        self.month_button.set_hexpand(True)
        self.month_button.get_style_context().add_class("mini-calendar-month")
        self.month_button.connect("clicked", self._show_months)
        header.pack_start(self.month_button, True, True, 0)
        self.year_button = Gtk.Button()
        self.year_button.set_relief(Gtk.ReliefStyle.NONE)
        self.year_label = Gtk.Label()
        self.year_button.add(self.year_label)
        self.year_button.get_style_context().add_class("mini-calendar-year")
        self.year_button.connect("clicked", self._show_years)
        header.pack_start(self.year_button, False, False, 0)
        for icon, offset in (("xsi-go-previous-symbolic", -1), ("xsi-go-next-symbolic", 1)):
            button = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.MENU)
            button.set_relief(Gtk.ReliefStyle.NONE)
            button.get_style_context().add_class("mini-calendar-nav")
            button.connect("clicked", self._change_month, offset)
            header.pack_start(button, False, False, 0)
        calendar_page.pack_start(header, False, False, 0)
        weekdays = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.week_corner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.week_corner.set_margin_end(4)
        corner_label = Gtk.Label()
        corner_label.set_size_request(22, -1)
        self.week_corner.pack_start(corner_label, False, False, 0)
        corner_separator = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        corner_separator.set_opacity(0)
        self.week_corner.pack_start(corner_separator, False, False, 0)
        self.week_corner.show_all()
        self.week_corner.set_no_show_all(True)
        self.week_corner.set_visible(show_week_numbers)
        weekdays.pack_start(self.week_corner, False, False, 0)
        self.weekday_labels = []
        for name in ordered_weekday_names(self.first_weekday):
            label = Gtk.Label(label=name)
            label.set_hexpand(True)
            label.get_style_context().add_class("mini-calendar-weekday")
            weekdays.pack_start(label, True, True, 0)
            self.weekday_labels.append(label)
        calendar_page.pack_start(weekdays, False, False, 0)
        self.weeks_box = Gtk.Grid(row_spacing=1, column_spacing=4)
        calendar_page.pack_start(self.weeks_box, False, False, 0)
        self.stack.add_named(calendar_page, "calendar")
        selector_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        selector_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        back = Gtk.Button.new_from_icon_name("xsi-go-previous-symbolic", Gtk.IconSize.MENU)
        back.set_relief(Gtk.ReliefStyle.NONE)
        back.connect("clicked", lambda _button: self.stack.set_visible_child_name("calendar"))
        selector_header.pack_start(back, False, False, 0)
        self.selector_title = Gtk.Label(xalign=0)
        self.selector_title.get_style_context().add_class("mini-calendar-selector-title")
        selector_header.pack_start(self.selector_title, True, True, 0)
        selector_page.pack_start(selector_header, False, False, 0)
        self.selector_scroll = Gtk.ScrolledWindow()
        self.selector_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.selector_scroll.set_min_content_height(205)
        self.selector_list = Gtk.ListBox()
        self.selector_list.set_activate_on_single_click(True)
        self.selector_list.connect("row-activated", self._selector_activated)
        self.selector_scroll.add(self.selector_list)
        selector_page.pack_start(self.selector_scroll, True, True, 0)
        self.stack.add_named(selector_page, "selector")
        self.pack_start(self.stack, False, False, 0)
        self._render()

    def set_date(self, date):
        if date != self.date:
            self.date = date
            self._render()

    def set_first_weekday(self, first_weekday):
        self.first_weekday = first_weekday
        for label, name in zip(
                self.weekday_labels, ordered_weekday_names(first_weekday)):
            label.set_text(name)
        self._render()

    def set_show_week_numbers(self, show_week_numbers):
        self.show_week_numbers = show_week_numbers
        self.week_corner.set_visible(show_week_numbers)
        self._render()

    def set_events(self, events):
        self.events = events
        if self._rendered_today != datetime.date.today():
            self._render()
            return
        colors = self._get_event_colors()
        for date, dots in self._day_dots.items():
            day_colors = colors.get(date, ())
            if dots.colors != day_colors:
                dots.colors = day_colors
                dots.queue_draw()

    def _show_months(self, _button):
        values = [(month, capitalize_first(datetime.date(2024, month, 1).strftime("%OB")))
                  for month in range(1, 13)]
        self._show_selector(_("Month"), "month", values, self.date.month)

    def _show_years(self, _button):
        first = max(1, self.date.year - 100)
        last = min(9999, self.date.year + 100)
        values = [(year, str(year)) for year in range(first, last + 1)]
        self._show_selector(_("Year"), "year", values, self.date.year)

    def _show_selector(self, title, kind, values, selected):
        self.selector_title.set_text(title)
        for child in self.selector_list.get_children():
            self.selector_list.remove(child)
        selected_row = None
        for value, label in values:
            row = Gtk.ListBoxRow()
            row.selector_kind = kind
            row.selector_value = value
            text = Gtk.Label(label=label, xalign=0)
            text.set_margin_start(10)
            text.set_margin_end(10)
            text.set_margin_top(5)
            text.set_margin_bottom(5)
            row.add(text)
            self.selector_list.add(row)
            if value == selected:
                selected_row = row
        self.selector_list.show_all()
        self.selector_list.select_row(selected_row)
        self.stack.set_visible_child_name("selector")
        GLib.idle_add(self._center_selector_row, selected_row)

    def _center_selector_row(self, row):
        if row is None:
            return False
        adjustment = self.selector_scroll.get_vadjustment()
        allocation = row.get_allocation()
        target = allocation.y - (adjustment.get_page_size() - allocation.height) / 2
        adjustment.set_value(max(adjustment.get_lower(),
                                 min(target, adjustment.get_upper() - adjustment.get_page_size())))
        return False

    def _selector_activated(self, _listbox, row):
        if row.selector_kind == "month":
            day = min(self.date.day,
                      calendar.monthrange(self.date.year, row.selector_value)[1])
            date = self.date.replace(month=row.selector_value, day=day)
        else:
            day = min(self.date.day,
                      calendar.monthrange(row.selector_value, self.date.month)[1])
            date = self.date.replace(year=row.selector_value, day=day)
        self.stack.set_visible_child_name("calendar")
        self._select_date(date)

    def _change_month(self, _button, offset):
        month, year = self.date.month + offset, self.date.year
        if month == 0:
            month, year = 12, year - 1
        elif month == 13:
            month, year = 1, year + 1
        day = min(self.date.day, calendar.monthrange(year, month)[1])
        self._select_date(datetime.date(year, month, day))

    def _select_date(self, date):
        self.date = date
        self._render()
        self.on_date_selected(date)

    def _render(self):
        self._rendered_today = datetime.date.today()
        self.month_label.set_text(capitalize_first(self.date.strftime("%OB")))
        self.year_label.set_text(str(self.date.year))
        for child in self.weeks_box.get_children():
            self.weeks_box.remove(child)
        self._day_dots = {}
        first = datetime.date(self.date.year, self.date.month, 1)
        grid_start = start_of_week(first, self.first_weekday)
        colors = self._get_event_colors()
        selected_week = start_of_week(self.date, self.first_weekday)
        for week_index in range(6):
            week_start = grid_start + datetime.timedelta(weeks=week_index)
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            row.get_style_context().add_class("mini-calendar-week")
            if week_start == selected_week:
                row.get_style_context().add_class("selected")
            # week_start is the date of our first day in the row, it could be Monday or Sunday
            # Find the date for Tuesday in this row to determine its ISO week number.
            # Python's weekday() always starts with Monday (on any locale), so Tuesday is always +1
            date = week_start
            while date.weekday() != 1:
                date += datetime.timedelta(days=1)
            if self.show_week_numbers:
                week_number = Gtk.Label(label=str(date.isocalendar()[1]))
                week_number.set_size_request(22, -1)
                week_number.get_style_context().add_class("mini-calendar-week-number")
                self.weeks_box.attach(week_number, 0, week_index, 1, 1)
            for day_offset in range(7):
                date = week_start + datetime.timedelta(days=day_offset)
                button = Gtk.Button()
                button.set_relief(Gtk.ReliefStyle.NONE)
                button.set_hexpand(True)
                button.get_style_context().add_class("mini-calendar-day")
                if date.month != self.date.month:
                    button.get_style_context().add_class("other-month")
                if date == self.date:
                    button.get_style_context().add_class("selected")
                if date == self._rendered_today:
                    button.get_style_context().add_class("today")
                content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                content.set_valign(Gtk.Align.CENTER)
                content.pack_start(Gtk.Label(label=str(date.day)), False, False, 0)
                dots = _EventDots(colors.get(date, ()))
                self._day_dots[date] = dots
                content.pack_start(dots, False, False, 0)
                button.add(content)
                button.connect("clicked", lambda _button, value=date: self._select_date(value))
                day_frame = Gtk.AspectFrame(xalign=0.5, yalign=0.5, ratio=1, obey_child=False)
                day_frame.set_shadow_type(Gtk.ShadowType.NONE)
                day_frame.add(button)
                row.pack_start(day_frame, True, True, 0)
            day_column = 2 if self.show_week_numbers else 0
            self.weeks_box.attach(row, day_column, week_index, 1, 1)
        if self.show_week_numbers:
            separator = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
            self.weeks_box.attach(separator, 1, 0, 1, 6)
        self.weeks_box.show_all()

    def _get_event_colors(self):
        result = {}
        month_start = datetime.date(self.date.year, self.date.month, 1)
        for event in self.events:
            start = event["date_start"]
            end = get_event_last_day(event)
            day = max(start, month_start - datetime.timedelta(days=7))
            while day <= end and day <= month_start + datetime.timedelta(days=42):
                colors = result.setdefault(day, [])
                color = event.get("calendar_color", DEFAULT_COLOR)
                if color not in colors and len(colors) < 4:
                    colors.append(color)
                day += datetime.timedelta(days=1)
        return result

class _EventDots(Gtk.DrawingArea):
    def __init__(self, colors):
        super().__init__()
        self.colors = colors
        self.set_size_request(-1, 5)
        self.connect("draw", self._draw)

    def _draw(self, widget, cr):
        if not self.colors:
            return False
        diameter, gap = 3, 2
        width = len(self.colors) * diameter + (len(self.colors) - 1) * gap
        x = (widget.get_allocated_width() - width) / 2
        for color in self.colors:
            rgba = Gdk.RGBA()
            rgba.parse(color)
            draw_circle(cr, rgba, x + diameter / 2, 2, diameter / 2)
            x += diameter + gap
        return False
