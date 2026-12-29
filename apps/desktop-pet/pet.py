#!/usr/bin/env python3
"""A tiny animated Wayland desktop companion."""
import argparse
import math
import time

import cairo
import gi

gi.require_foreign("cairo")
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell

WIDTH, HEIGHT = 152, 144


def color(ctx, hex_color):
    ctx.set_source_rgb(*(int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4)))


def oval(ctx, x, y, rx, ry, fill):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1, 0, math.tau)
    ctx.restore()
    color(ctx, fill)
    ctx.fill()


def stroke(ctx, points, tint, width):
    ctx.move_to(*points[0])
    for point in points[1:]:
        ctx.line_to(*point)
    color(ctx, tint)
    ctx.set_line_width(width)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()


def paint(ctx, elapsed, happy=False, sleeping=False):
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.paint()
    ctx.set_operator(cairo.OPERATOR_OVER)
    ctx.save()
    bounce = 0 if sleeping else 1.5 * math.sin(elapsed * 2.5)
    if happy:
        bounce -= abs(math.sin(elapsed * 9)) * 6
    ctx.translate(0, bounce)

    outline, orange, dark, cream = "603b33", "efac64", "ce7543", "fff0d9"
    ctx.set_source_rgba(0.13, 0.09, 0.08, 0.20)
    ctx.save()
    ctx.translate(76, 130)
    ctx.scale(53, 7)
    ctx.arc(0, 0, 1, 0, math.tau)
    ctx.fill()
    ctx.restore()

    # Curved tail with a gently moving tip.
    sway = 0 if sleeping else math.sin(elapsed * 2.7) * 10
    for tint, width in ((outline, 19), (dark, 13)):
        ctx.move_to(104, 112)
        ctx.curve_to(143, 128, 142 + sway, 82, 126 + sway, 77)
        color(ctx, tint)
        ctx.set_line_width(width)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()

    oval(ctx, 79, 106, 39, 27, outline)
    oval(ctx, 79, 104, 36, 25, orange)
    oval(ctx, 76, 111, 24, 18, cream)
    for x in (49, 99):
        oval(ctx, x, 125, 16, 8, outline)
        oval(ctx, x, 123, 13, 6, cream)

    # Ears and rounded head.
    for x, direction in ((36, 1), (105, -1)):
        ctx.move_to(x - 11 * direction, 65)
        ctx.line_to(x - 7 * direction, 23)
        ctx.line_to(x + 25 * direction, 45)
        ctx.close_path()
        color(ctx, outline)
        ctx.fill()
        ctx.move_to(x - 6 * direction, 54)
        ctx.line_to(x - 3 * direction, 33)
        ctx.line_to(x + 15 * direction, 47)
        ctx.close_path()
        color(ctx, "e79891")
        ctx.fill()
    oval(ctx, 71, 70, 48, 39, outline)
    oval(ctx, 71, 68, 45, 37, orange)
    for x in (59, 71, 83):
        stroke(ctx, [(x, 35), (x, 44)], dark, 4)
    oval(ctx, 51, 83, 19, 15, cream)
    oval(ctx, 91, 83, 19, 15, cream)

    blink = sleeping or elapsed % 5.4 > 5.20
    for x in (49, 93):
        if blink or happy:
            stroke(ctx, [(x - 7, 65), (x, 69), (x + 7, 65)], outline, 3)
        else:
            oval(ctx, x, 65, 7, 10, outline)
            oval(ctx, x - 2, 62, 2, 3, "ffffff")
        oval(ctx, x + (-10 if x < 70 else 10), 80, 7, 3, "e99587")
    oval(ctx, 71, 78, 5, 4, outline)
    stroke(ctx, [(71, 81), (71, 86), (65, 89), (61, 86)], outline, 2)
    stroke(ctx, [(71, 86), (77, 89), (81, 86)], outline, 2)
    for dy in (-3, 3):
        stroke(ctx, [(43, 84 + dy), (28, 83 + dy * 2)], outline, 1.5)
        stroke(ctx, [(99, 84 + dy), (114, 83 + dy * 2)], outline, 1.5)

    if happy:
        color(ctx, "e36c83")
        ctx.move_to(71, 21)
        ctx.curve_to(47, 5, 68, -5, 71, 8)
        ctx.curve_to(76, -5, 95, 5, 71, 21)
        ctx.fill()
    elif sleeping:
        color(ctx, outline)
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(16)
        ctx.move_to(116, 34)
        ctx.show_text("z")
        ctx.set_font_size(21)
        ctx.move_to(128, 20)
        ctx.show_text("z")
    ctx.restore()


class Pet(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="local.calmoney.DesktopPet",
                         flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.started = time.monotonic()
        self.happy_until = 0
        self.sleeping = False
        self.window = None

    def do_activate(self):
        if self.window:
            return
        if not GtkLayerShell.is_supported():
            raise RuntimeError("Desktop Pet requires a Wayland layer-shell compositor.")
        self.window = Gtk.ApplicationWindow(application=self)
        self.window.set_title("Desktop Pet")
        self.window.set_decorated(False)
        self.window.set_resizable(False)
        self.window.set_app_paintable(True)
        self.window.set_visual(self.window.get_screen().get_rgba_visual())
        GtkLayerShell.init_for_window(self.window)
        GtkLayerShell.set_namespace(self.window, "desktop-pet")
        GtkLayerShell.set_layer(self.window, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_anchor(self.window, GtkLayerShell.Edge.BOTTOM, True)
        GtkLayerShell.set_anchor(self.window, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_margin(self.window, GtkLayerShell.Edge.BOTTOM, 12)
        GtkLayerShell.set_margin(self.window, GtkLayerShell.Edge.RIGHT, 18)
        GtkLayerShell.set_keyboard_mode(self.window, GtkLayerShell.KeyboardMode.NONE)
        self.canvas = Gtk.DrawingArea()
        self.canvas.set_size_request(WIDTH, HEIGHT)
        self.canvas.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.canvas.connect("draw", self.draw)
        self.canvas.connect("button-press-event", self.click)
        self.window.add(self.canvas)
        self.window.show_all()
        GLib.timeout_add(100, self.tick)

    def tick(self):
        self.canvas.queue_draw()
        return GLib.SOURCE_CONTINUE

    def draw(self, _widget, ctx):
        now = time.monotonic()
        paint(ctx, now - self.started, now < self.happy_until, self.sleeping)

    def click(self, _widget, event):
        if event.button == 1:
            self.sleeping = False
            self.happy_until = time.monotonic() + 2.5
        elif event.button == 3:
            menu = Gtk.Menu()
            sleep = Gtk.MenuItem(label="Wake up" if self.sleeping else "Take a nap")
            sleep.connect("activate", self.toggle_sleep)
            menu.append(sleep)
            quit_item = Gtk.MenuItem(label="Close pet")
            quit_item.connect("activate", lambda *_: self.quit())
            menu.append(quit_item)
            menu.show_all()
            menu.popup_at_pointer(event)
        return True

    def toggle_sleep(self, *_):
        self.sleeping = not self.sleeping
        self.happy_until = 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", help="Render a PNG and exit")
    args = parser.parse_args()
    if args.preview:
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, WIDTH, HEIGHT)
        paint(cairo.Context(surface), 0)
        surface.write_to_png(args.preview)
    else:
        raise SystemExit(Pet().run([]))
