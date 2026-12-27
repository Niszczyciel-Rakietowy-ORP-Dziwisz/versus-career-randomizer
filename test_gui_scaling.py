import random
import sys
import tkinter as tk
import tempfile
import unittest
from unittest import mock
from pathlib import Path

import customtkinter as ctk

from versus_randomizer_gui import (
    APP_ICON_PATH,
    CAREER_STRENGTH,
    CAREER_STRENGTH_MIN,
    CHARACTERS,
    PresetStore,
    VersusRandomizerApp,
    active_character_pool,
    team_strength,
    weighted_choice,
)


def descendants(parent):
    for child in parent.winfo_children():
        yield child
        yield from descendants(child)


class GuiScalingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.preset_directory = tempfile.TemporaryDirectory()
        preset_store = PresetStore(Path(cls.preset_directory.name) / "presets.json")
        with (
            mock.patch.object(ctk.CTk, "winfo_screenwidth", return_value=1920),
            mock.patch.object(ctk.CTk, "winfo_screenheight", return_value=1080),
        ):
            cls.app = VersusRandomizerApp(preset_store=preset_store)
        cls.app.attributes("-alpha", 0.0)
        cls.app.update()
        cls.widgets = list(descendants(cls.app))
        cls.menu = next(widget for widget in cls.widgets if isinstance(widget, ctk.CTkOptionMenu))

    @classmethod
    def tearDownClass(cls):
        cls.app.destroy()
        cls.preset_directory.cleanup()

    def label(self, text):
        return next(
            widget for widget in self.widgets
            if isinstance(widget, ctk.CTkLabel) and widget.cget("text") == text
        )

    def font_pixels(self, widget):
        font = widget.tk.call(widget._w, "cget", "-font")
        return abs(int(self.app.tk.splitlist(font)[1]))

    def assert_header_fits(self):
        title = self.label("Vermintide 2 - Career Randomizer")
        self.assertGreaterEqual(title.winfo_width(), title._label.winfo_reqwidth())
        self.assertEqual(title.cget("text"), self.app.title())
        self.assertAlmostEqual(
            title.winfo_rootx() + title.winfo_width() / 2,
            self.app.winfo_rootx() + self.app.winfo_width() / 2,
            delta=1,
        )
        self.assertLessEqual(
            title.winfo_rootx() + title.winfo_width(),
            self.label("UI Scale:").winfo_rootx(),
        )
        self.assertGreaterEqual(self.menu.winfo_rootx(), self.app.winfo_rootx())
        self.assertLessEqual(
            self.menu.winfo_rootx() + self.menu.winfo_width(),
            self.app.winfo_rootx() + self.app.winfo_width(),
        )

    def assert_results_aligned(self):
        header = self.label("Randomized Career")
        for label in self.app.result_labels:
            self.assertAlmostEqual(
                header._label.winfo_rootx() + header._label.winfo_width() / 2,
                label.winfo_rootx() + label.winfo_width() / 2,
                delta=1,
            )

    def randomize_with_seed(self, seed):
        with mock.patch("versus_randomizer_gui_new.random.SystemRandom") as system_random:
            system_random.return_value.randint.return_value = seed
            self.app.randomize()

    def test_application_uses_the_career_randomizer_icon(self):
        self.assertTrue(APP_ICON_PATH.is_file())
        if sys.platform == "win32":
            self.assertTrue(self.app._iconbitmap_method_called)
        else:
            self.assertIsNotNone(self.app._application_icon_image)
            self.assertEqual(self.app._application_icon_image.width(), 256)

    def test_player_name_fields_make_room_for_two_extra_characters(self):
        entry = next(
            widget for widget in descendants(self.app.tabview.tab("Team Setup"))
            if isinstance(widget, ctk.CTkEntry)
        )
        header = self.label("Player Names (up to 4)")
        expected_width = 200 + 2 * entry.cget("font").measure("0")

        self.assertEqual(entry.cget("width"), expected_width)
        self.assertEqual(header.cget("width"), expected_width)

    def test_player_placeholders_are_visible_and_seed_controls_are_removed(self):
        for entry in self.app.player_entries:
            with self.subTest(placeholder=entry.cget("placeholder_text")):
                placeholder = entry.cget("placeholder_text")
                self.assertIsNone(entry.cget("textvariable"))
                self.assertEqual(entry.get(), "")
                self.assertTrue(entry._placeholder_text_active)
                self.assertEqual(entry._entry.get(), placeholder)

        team_tab_widgets = list(descendants(self.app.tabview.tab("Team Setup")))
        self.assertFalse(any(
            isinstance(widget, ctk.CTkEntry)
            and widget.cget("placeholder_text") == "Leave empty for random"
            for widget in team_tab_widgets
        ))
        self.assertFalse(any(
            isinstance(widget, ctk.CTkLabel)
            and widget.cget("text") == "Random Seed (optional)"
            for widget in team_tab_widgets
        ))
        buttons = [
            widget for widget in team_tab_widgets
            if isinstance(widget, ctk.CTkButton)
        ]
        self.assertFalse(any(
            button.cget("text") in {"Use Seed", "Reroll"}
            for button in buttons
        ))

        original_names = [entry.get() for entry in self.app.player_entries]
        try:
            self.app._apply_preset("nicknames", ["", "Ranger", "", ""])
            for entry in (self.app.player_entries[0], self.app.player_entries[2], self.app.player_entries[3]):
                self.assertEqual(entry.get(), "")
                self.assertTrue(entry._placeholder_text_active)
                self.assertEqual(entry._entry.get(), entry.cget("placeholder_text"))
        finally:
            self.app._apply_preset("nicknames", original_names)

    def test_team_setup_header_results_and_title_have_visual_spacing(self):
        names_heading = self.label("Player Names (up to 4)")
        header_frame = names_heading.master
        self.assertEqual(header_frame.cget("fg_color"), "transparent")
        self.assertEqual(names_heading.cget("text"), "Player Names (up to 4)")
        self.assertTrue(any(
            isinstance(widget, ctk.CTkFrame)
            and widget.cget("fg_color") == "#464657"
            for widget in header_frame.winfo_children()
        ))

        original_results = [
            (result.cget("text"), result.cget("text_color"))
            for result in self.app.result_labels
        ]
        try:
            for result in self.app.result_labels:
                result.configure(text="—", text_color="#8A8A9B")
                self.assertEqual(result.cget("text"), "—")
                self.assertEqual(result.cget("text_color"), "#8A8A9B")
                self.assertEqual(result._label.cget("padx"), 6)
        finally:
            for result, (text, color) in zip(self.app.result_labels, original_results):
                result.configure(text=text, text_color=color)

    def test_credits_button_is_in_upper_left_and_opens_credits_dialog(self):
        self.app.update_idletasks()
        title_frame = self.app.credits_button.master
        title = self.label("Vermintide 2 - Career Randomizer")
        self.assertEqual(self.app.credits_button.cget("text"), "Credits")
        self.assertLess(self.app.credits_button.winfo_rootx(), title.winfo_rootx())
        self.assertLess(
            self.app.credits_button.winfo_rooty(),
            self.app.winfo_rooty() + self.app.winfo_height() / 2,
        )
        self.assertIs(title_frame, title.master)
        self.assertNotIn("Credits", self.app.tabview._name_list)

        with mock.patch(
            "versus_randomizer_gui_new.random.SystemRandom"
        ) as system_random:
            system_random.return_value.randrange.return_value = 0
            self.app.credits_button.invoke()
        self.app.update()
        dialog = self.app.credits_dialog
        try:
            self.assertTrue(dialog.winfo_ismapped())
            self.assertGreater(dialog.winfo_height(), self.app.winfo_height())
            self.assertGreaterEqual(dialog.winfo_rooty(), 0)
            self.assertLessEqual(
                dialog.winfo_rooty() + dialog.winfo_height(),
                self.app.winfo_screenheight(),
            )
            labels = [
                widget.cget("text")
                for widget in descendants(dialog)
                if isinstance(widget, ctk.CTkLabel)
            ]
            credits_textbox = next(
                widget for widget in descendants(dialog)
                if isinstance(widget, ctk.CTkTextbox)
            )
            gallery_canvas = max(
                (
                    widget for widget in descendants(dialog)
                    if isinstance(widget, tk.Canvas)
                ),
                key=lambda widget: len(widget.find_all()),
            )
            credits_text = credits_textbox.get("1.0", "end-1c")

            self.assertIn("Special thanks", labels)
            self.assertIn("FaLLeN's Gallery", labels)
            self.assertIn("Xasthur", credits_text)
            self.assertNotIn("*Xasthur*", credits_text)
            xasthur_range = credits_textbox.tag_nextrange("highlight", "1.0")
            self.assertEqual(credits_textbox.get(*xasthur_range), "Xasthur")
            self.assertEqual(
                credits_textbox.tag_cget("highlight", "foreground"),
                "#FFD700",
            )
            self.assertEqual(
                int(credits_textbox.tag_cget("highlight", "underline")),
                1,
            )

            strikethrough_range = credits_textbox.tag_nextrange(
                "strikethrough",
                "1.0",
            )
            self.assertEqual(
                credits_textbox.get(*strikethrough_range),
                "a lot of bastards",
            )
            self.assertEqual(
                int(credits_textbox.tag_cget("strikethrough", "overstrike")),
                1,
            )
            self.assertEqual(credits_textbox.cget("state"), "disabled")
            self.assertIsNotNone(credits_textbox.dlineinfo("end-1c"))
            gallery_images = sorted(
                (Path(__file__).resolve().parent / "fallens_gallery").glob("*.png"),
                key=lambda path: path.name.casefold(),
            )
            gallery_items = gallery_canvas.find_all()
            self.assertEqual(len(gallery_items), len(gallery_images))
            self.assertGreater(len(gallery_items), 0)
            canvas_width = gallery_canvas.winfo_width()
            canvas_height = gallery_canvas.winfo_height()
            scale = ctk.ScalingTracker.get_widget_scaling(self.app)
            self.assertEqual(round(canvas_width / scale), 640)
            self.assertEqual(round(canvas_height / scale), 300)
            image_widths = [
                int(self.app.tk.call("image", "width", gallery_canvas.itemcget(item, "image")))
                for item in gallery_items
            ]
            image_heights = [
                int(self.app.tk.call("image", "height", gallery_canvas.itemcget(item, "image")))
                for item in gallery_items
            ]
            self.assertGreater(max(image_widths), 300)
            self.assertGreater(max(image_heights), 200)
            self.assertTrue(all(width <= canvas_width for width in image_widths))
            self.assertTrue(all(height <= canvas_height for height in image_heights))

            first_image = gallery_items[0]
            initial_x, image_y = gallery_canvas.coords(first_image)
            image_width = int(
                self.app.tk.call(
                    "image",
                    "width",
                    gallery_canvas.itemcget(first_image, "image"),
                )
            )
            with mock.patch.object(self.app, "_open_gallery_image") as open_image:
                gallery_canvas.event_generate(
                    "<Button-1>",
                    x=round(initial_x + min(5, image_width // 2)),
                    y=round(image_y),
                )
                self.app.update()
                open_image.assert_called_once_with(gallery_images[0])

            initial_x = gallery_canvas.coords(first_image)[0]
            animation_wait = tk.BooleanVar(master=self.app)
            dialog.after(180, lambda: animation_wait.set(True))
            self.app.wait_variable(animation_wait)
            self.assertLess(gallery_canvas.coords(first_image)[0], initial_x)

            self.assertTrue(
                all(
                    widget.winfo_ismapped()
                    for widget in descendants(dialog)
                    if isinstance(widget, ctk.CTkLabel)
                )
            )
        finally:
            if dialog.winfo_exists():
                close_button = next(
                    widget for widget in descendants(dialog)
                    if isinstance(widget, ctk.CTkButton)
                    and widget.cget("text") == "Close"
                )
                close_button.invoke()
            self.app.update()

    def test_gallery_sequence_starts_at_random_sorted_image(self):
        gallery_images = sorted(
            (Path(__file__).resolve().parent / "fallens_gallery").glob("*.png"),
            key=lambda path: path.name.casefold(),
        )
        start_index = 3
        self.assertGreater(len(gallery_images), start_index + 1)

        with mock.patch(
            "versus_randomizer_gui_new.random.SystemRandom"
        ) as system_random:
            system_random.return_value.randrange.return_value = start_index
            self.app.credits_button.invoke()
            self.app.update()

        dialog = self.app.credits_dialog
        try:
            gallery_canvas = max(
                (
                    widget for widget in descendants(dialog)
                    if isinstance(widget, tk.Canvas)
                ),
                key=lambda widget: len(widget.find_all()),
            )
            gallery_items = gallery_canvas.find_all()
            self.assertEqual(len(gallery_items), len(gallery_images))
            self.assertEqual(system_random.return_value.randrange.call_args.args, (len(gallery_images),))

            first_item = gallery_items[0]
            image_name = gallery_canvas.itemcget(first_item, "image")
            image_width = int(self.app.tk.call("image", "width", image_name))
            image_x, image_y = gallery_canvas.coords(first_item)
            with mock.patch.object(self.app, "_open_gallery_image") as open_image:
                gallery_canvas.event_generate(
                    "<Button-1>",
                    x=max(1, round(image_x + min(5, image_width // 2))),
                    y=round(image_y),
                )
                self.app.update_idletasks()
                open_image.assert_called_once_with(gallery_images[start_index])

            second_item = gallery_items[1]
            second_image_width = int(
                self.app.tk.call(
                    "image",
                    "width",
                    gallery_canvas.itemcget(second_item, "image"),
                )
            )
            second_x, second_y = gallery_canvas.coords(second_item)
            with mock.patch.object(self.app, "_open_gallery_image") as open_image:
                gallery_canvas.event_generate(
                    "<Button-1>",
                    x=round(second_x + min(5, second_image_width // 2)),
                    y=round(second_y),
                )
                self.app.update_idletasks()
                open_image.assert_called_once_with(
                    gallery_images[(start_index + 1) % len(gallery_images)]
                )
        finally:
            if dialog.winfo_exists():
                close_button = next(
                    widget for widget in descendants(dialog)
                    if isinstance(widget, ctk.CTkButton)
                    and widget.cget("text") == "Close"
                )
                close_button.invoke()
            self.app.update()

    def test_gallery_navigation_buttons_select_previous_and_next_photo(self):
        self.app.credits_button.invoke()
        self.app.update()
        dialog = self.app.credits_dialog
        try:
            gallery_canvas = max(
                (
                    widget for widget in descendants(dialog)
                    if isinstance(widget, tk.Canvas)
                ),
                key=lambda widget: len(widget.find_all()),
            )
            gallery_items = sorted(
                gallery_canvas.find_all(),
                key=lambda item: gallery_canvas.coords(item)[0],
            )
            first_item, next_item = gallery_items[:2]
            first_x = gallery_canvas.coords(first_item)[0]
            navigation_buttons = {
                widget.cget("text"): widget
                for widget in descendants(dialog)
                if isinstance(widget, ctk.CTkButton)
                and widget.cget("text") in ("‹", "›")
            }
            self.assertEqual(set(navigation_buttons), {"‹", "›"})
            self.assertLess(
                navigation_buttons["‹"].winfo_rootx(),
                navigation_buttons["›"].winfo_rootx(),
            )

            navigation_buttons["›"].invoke()
            self.app.update_idletasks()
            self.assertAlmostEqual(
                gallery_canvas.coords(next_item)[0],
                first_x,
                delta=1,
            )

            navigation_buttons["‹"].invoke()
            self.app.update_idletasks()
            self.assertAlmostEqual(
                gallery_canvas.coords(first_item)[0],
                first_x,
                delta=1,
            )
        finally:
            if dialog.winfo_exists():
                close_button = next(
                    widget for widget in descendants(dialog)
                    if isinstance(widget, ctk.CTkButton)
                    and widget.cget("text") == "Close"
                )
                close_button.invoke()
            self.app.update()

    def test_gallery_image_opens_at_native_resolution_in_separate_window(self):
        image_paths = sorted(
            (Path(__file__).resolve().parent / "fallens_gallery").glob("*.png"),
            key=lambda path: path.name.casefold(),
        )
        image_path = image_paths[0]
        self.app.credits_button.invoke()
        self.app.update()
        credits_dialog = self.app.credits_dialog
        viewer = None
        try:
            viewer = self.app._open_gallery_image(image_path)
            self.app.update()
            self.assertIsNot(viewer, credits_dialog)
            self.assertTrue(viewer.winfo_ismapped())

            image_canvas = next(
                widget for widget in descendants(viewer)
                if isinstance(widget, tk.Canvas)
                and widget.find_withtag("full_resolution_image")
            )
            image_item = image_canvas.find_withtag("full_resolution_image")[0]
            image_name = image_canvas.itemcget(image_item, "image")
            displayed_width = int(self.app.tk.call("image", "width", image_name))
            displayed_height = int(self.app.tk.call("image", "height", image_name))
            original = tk.PhotoImage(master=self.app, file=str(image_path))
            self.assertEqual(displayed_width, original.width())
            self.assertEqual(displayed_height, original.height())
            self.assertEqual(
                tuple(map(int, image_canvas.cget("scrollregion").split())),
                (0, 0, original.width(), original.height()),
            )
        finally:
            if viewer is not None and viewer.winfo_exists():
                viewer.destroy()
            if credits_dialog.winfo_exists():
                close_button = next(
                    widget for widget in descendants(credits_dialog)
                    if isinstance(widget, ctk.CTkButton)
                    and widget.cget("text") == "Close"
                )
                close_button.invoke()
            self.app.update()

    def test_gallery_viewer_zoom_controls_update_image_and_scrollbars(self):
        image_path = sorted(
            (Path(__file__).resolve().parent / "fallens_gallery").glob("*.png"),
            key=lambda path: path.name.casefold(),
        )[0]
        viewer = self.app._open_gallery_image(image_path)
        self.app.update()
        try:
            image_canvas = next(
                widget for widget in descendants(viewer)
                if isinstance(widget, tk.Canvas)
                and widget.find_withtag("full_resolution_image")
            )
            zoom_buttons = [
                widget for widget in descendants(viewer)
                if isinstance(widget, ctk.CTkButton)
            ]
            zoom_out = next(widget for widget in zoom_buttons if widget.cget("text") == "-")
            zoom_status = next(
                widget for widget in zoom_buttons if widget.cget("text") == "100%"
            )
            zoom_in = next(widget for widget in zoom_buttons if widget.cget("text") == "+")
            horizontal_scrollbar = next(
                widget for widget in descendants(viewer)
                if isinstance(widget, ctk.CTkScrollbar)
                and widget.cget("orientation") == "horizontal"
            )
            vertical_scrollbar = next(
                widget for widget in descendants(viewer)
                if isinstance(widget, ctk.CTkScrollbar)
                and widget.cget("orientation") == "vertical"
            )
            original = tk.PhotoImage(master=self.app, file=str(image_path))

            zoom_in.invoke()
            self.app.update()
            zoomed_name = image_canvas.itemcget(
                image_canvas.find_withtag("full_resolution_image")[0],
                "image",
            )
            self.assertGreater(
                int(self.app.tk.call("image", "width", zoomed_name)),
                original.width(),
            )
            self.assertEqual(zoom_status.cget("text"), "150%")
            self.assertTrue(horizontal_scrollbar.winfo_ismapped())
            self.assertTrue(vertical_scrollbar.winfo_ismapped())

            zoom_status.invoke()
            self.app.update()
            reset_name = image_canvas.itemcget(
                image_canvas.find_withtag("full_resolution_image")[0],
                "image",
            )
            self.assertEqual(
                int(self.app.tk.call("image", "width", reset_name)),
                original.width(),
            )
            self.assertFalse(horizontal_scrollbar.winfo_ismapped())
            self.assertFalse(vertical_scrollbar.winfo_ismapped())

            zoom_out.invoke()
            self.app.update()
            reduced_name = image_canvas.itemcget(
                image_canvas.find_withtag("full_resolution_image")[0],
                "image",
            )
            self.assertLess(
                int(self.app.tk.call("image", "width", reduced_name)),
                original.width(),
            )

            image_canvas.event_generate("<MouseWheel>", delta=120)
            self.app.update()
            self.assertEqual(zoom_status.cget("text"), "100%")
        finally:
            if viewer.winfo_exists():
                viewer.destroy()
            self.app.update()

    def test_gallery_viewer_can_pan_with_left_mouse_drag(self):
        image_path = Path(__file__).resolve().parent / "fallens_gallery" / "fallen1.png"
        original_scale = self.app.scale_display_var.get()
        viewer = None

        try:
            self.menu._dropdown_callback("100%")
            viewer = self.app._open_gallery_image(image_path)
            viewer.geometry("360x280")
            self.app.update()
            image_canvas = next(
                widget for widget in descendants(viewer)
                if isinstance(widget, tk.Canvas)
                and widget.find_withtag("full_resolution_image")
            )
            initial_x = image_canvas.xview()[0]
            scrollregion = tuple(map(int, image_canvas.cget("scrollregion").split()))
            self.assertGreater(scrollregion[2], image_canvas.winfo_width())

            image_canvas.event_generate("<ButtonPress-1>", x=100, y=100)
            image_canvas.event_generate("<B1-Motion>", x=40, y=100)
            self.app.update()
            self.assertGreater(image_canvas.xview()[0], initial_x)
            image_canvas.event_generate("<ButtonRelease-1>", x=40, y=100)
            self.app.update()
        finally:
            if viewer is not None and viewer.winfo_exists():
                viewer.destroy()
            self.menu._dropdown_callback(original_scale)
            self.app.update()

    def test_gallery_viewport_refresh_settles_for_extreme_aspect_ratios(self):
        gallery_path = Path(__file__).resolve().parent / "fallens_gallery"
        for image_name in ("IMG_1231.png", "FaLLeN_Finished_A_Game.png"):
            with self.subTest(image=image_name):
                viewer = self.app._open_gallery_image(gallery_path / image_name)
                self.app.update()
                try:
                    buttons = [
                        widget for widget in descendants(viewer)
                        if isinstance(widget, ctk.CTkButton)
                    ]
                    zoom_in = next(
                        widget for widget in buttons if widget.cget("text") == "+"
                    )
                    zoom_reset = next(
                        widget for widget in buttons
                        if widget.cget("text") == "100%"
                    )
                    zoom_in.invoke()
                    self.app.update()
                    zoom_reset.invoke()
                    self.app.update()

                    image_canvas = next(
                        widget for widget in descendants(viewer)
                        if isinstance(widget, tk.Canvas)
                        and widget.find_withtag("full_resolution_image")
                    )
                    displayed_name = image_canvas.itemcget(
                        image_canvas.find_withtag("full_resolution_image")[0],
                        "image",
                    )
                    original = tk.PhotoImage(
                        master=self.app,
                        file=str(gallery_path / image_name),
                    )
                    self.assertEqual(
                        int(self.app.tk.call("image", "width", displayed_name)),
                        original.width(),
                    )
                    self.assertEqual(
                        int(self.app.tk.call("image", "height", displayed_name)),
                        original.height(),
                    )
                finally:
                    if viewer.winfo_exists():
                        viewer.destroy()
                    self.app.update()

    def test_gallery_viewer_frame_matches_photo_at_increased_ui_scales(self):
        image_path = sorted(
            (Path(__file__).resolve().parent / "fallens_gallery").glob("*.png"),
            key=lambda path: path.name.casefold(),
        )[0]
        original_scale = self.app.scale_display_var.get()
        original_geometry = self.app.geometry()
        viewer = None
        try:
            for scale_label in ("125%", "150%", "200%"):
                with self.subTest(scale=scale_label):
                    self.menu._dropdown_callback(scale_label)
                    self.app.update_idletasks()
                    viewer = self.app._open_gallery_image(image_path)
                    self.app.update()

                    image_canvas = next(
                        widget for widget in descendants(viewer)
                        if isinstance(widget, tk.Canvas)
                        and widget.find_withtag("full_resolution_image")
                    )
                    original = tk.PhotoImage(master=self.app, file=str(image_path))
                    self.assertAlmostEqual(
                        image_canvas.winfo_width(),
                        original.width(),
                        delta=2,
                    )
                    self.assertAlmostEqual(
                        image_canvas.winfo_height(),
                        original.height(),
                        delta=2,
                    )
                    viewer.destroy()
                    viewer = None
        finally:
            if viewer is not None and viewer.winfo_exists():
                viewer.destroy()
            self.menu._dropdown_callback(original_scale)
            self.app.geometry(original_geometry)
            self.app.update()

    def test_credits_gallery_keeps_scrolling_while_hovering_photos_and_buttons(self):
        self.app.credits_button.invoke()
        self.app.update()
        dialog = self.app.credits_dialog
        try:
            gallery_canvas = max(
                (
                    widget for widget in descendants(dialog)
                    if isinstance(widget, tk.Canvas)
                ),
                key=lambda widget: len(widget.find_all()),
            )
            gallery_items = sorted(
                gallery_canvas.find_all(),
                key=lambda item: gallery_canvas.coords(item)[0],
            )
            first_item, next_item = gallery_items[:2]
            navigation_buttons = {
                widget.cget("text"): widget
                for widget in descendants(dialog)
                if isinstance(widget, ctk.CTkButton)
                and widget.cget("text") in ("‹", "›")
            }

            gallery_canvas.event_generate("<Enter>")
            self.app.update()
            first_x = gallery_canvas.coords(first_item)[0]

            hover_wait = tk.BooleanVar(master=self.app)
            dialog.after(160, lambda: hover_wait.set(True))
            self.app.wait_variable(hover_wait)
            self.assertLess(gallery_canvas.coords(first_item)[0], first_x)

            navigation_buttons["›"].event_generate("<Enter>")
            self.app.update()
            button_x = gallery_canvas.coords(next_item)[0]
            button_wait = tk.BooleanVar(master=self.app)
            dialog.after(160, lambda: button_wait.set(True))
            self.app.wait_variable(button_wait)
            self.assertLess(gallery_canvas.coords(next_item)[0], button_x)

            first_x = gallery_canvas.coords(first_item)[0]
            navigation_buttons["›"].invoke()
            self.app.update_idletasks()
            self.assertAlmostEqual(
                gallery_canvas.coords(next_item)[0],
                first_x,
                delta=1,
            )

            after_navigation_x = gallery_canvas.coords(next_item)[0]
            navigation_wait = tk.BooleanVar(master=self.app)
            dialog.after(160, lambda: navigation_wait.set(True))
            self.app.wait_variable(navigation_wait)
            self.assertLess(gallery_canvas.coords(next_item)[0], after_navigation_x)
        finally:
            if dialog.winfo_exists():
                close_button = next(
                    widget for widget in descendants(dialog)
                    if isinstance(widget, ctk.CTkButton)
                    and widget.cget("text") == "Close"
                )
                close_button.invoke()
            self.app.update()

    def test_gallery_viewer_supports_keyboard_zoom_and_escape_shortcuts(self):
        image_path = sorted(
            (Path(__file__).resolve().parent / "fallens_gallery").glob("*.png"),
            key=lambda path: path.name.casefold(),
        )[0]
        viewer = self.app._open_gallery_image(image_path)
        self.app.update()
        try:
            zoom_status = next(
                widget for widget in descendants(viewer)
                if isinstance(widget, ctk.CTkButton) and widget.cget("text") == "100%"
            )

            viewer.event_generate("<KeyPress-plus>")
            self.app.update()
            self.assertEqual(zoom_status.cget("text"), "150%")

            viewer.event_generate("<KeyPress-equal>")
            self.app.update()
            self.assertEqual(zoom_status.cget("text"), "200%")

            viewer.event_generate("<KeyPress-minus>")
            self.app.update()
            self.assertEqual(zoom_status.cget("text"), "150%")

            viewer.event_generate("<KeyPress-0>")
            self.app.update()
            self.assertEqual(zoom_status.cget("text"), "100%")

            viewer.event_generate("<Escape>")
            self.app.update()
            self.assertFalse(viewer.winfo_exists())
        finally:
            if viewer.winfo_exists():
                viewer.destroy()
            self.app.update()

    def test_preset_controls_are_separate_at_top_right_of_each_tab(self):
        nickname_controls = self.app.preset_controls["nicknames"]
        weight_controls = self.app.preset_controls["weights"]
        self.assertIsNot(nickname_controls["menu"], weight_controls["menu"])

        original_tab = self.app.tabview.get()
        toolbar_positions = {}
        try:
            for category, tab_name in (
                ("nicknames", "Team Setup"),
                ("weights", "Character Weights"),
            ):
                self.app.tabview.set(tab_name)
                self.app.update_idletasks()
                controls = self.app.preset_controls[category]
                toolbar = controls["toolbar"]
                tab = self.app.tabview.tab(tab_name)
                self.assertIs(toolbar.master, tab)
                toolbar_positions[category] = (
                    toolbar.winfo_rootx(),
                    toolbar.winfo_rooty(),
                )

                if category == "nicknames":
                    players_frame = self.app.result_labels[0].master.master.master
                    self.assertGreater(players_frame.winfo_rooty(), toolbar.winfo_rooty())
                else:
                    weights_content = next(
                        widget for widget in descendants(tab)
                        if isinstance(widget, ctk.CTkScrollableFrame)
                    )
                    self.assertGreater(weights_content.winfo_rooty(), toolbar.winfo_rooty())

                actions = controls["menu"].master
                self.assertLessEqual(
                    actions.winfo_rootx() + actions.winfo_width(),
                    toolbar.winfo_rootx() + toolbar.winfo_width(),
                )
                self.assertIsNotNone(controls["menu"].cget("command"))
            self.assertNotIn("reset_button", nickname_controls)
            self.assertEqual(
                [
                    nickname_controls[key].cget("text")
                    for key in ("save_button", "clear_button", "edit_button")
                ],
                ["Save", "Clear", "Edit"],
            )
            self.assertNotIn("clear_button", weight_controls)
            self.assertEqual(
                [
                    weight_controls[key].cget("text")
                    for key in ("save_button", "reset_button", "edit_button")
                ],
                ["Save", "Reset", "Edit"],
            )
        finally:
            self.app.tabview.set(original_tab)
            self.app.update_idletasks()

        self.assertAlmostEqual(
            toolbar_positions["nicknames"][0],
            toolbar_positions["weights"][0],
            delta=1,
        )
        self.assertAlmostEqual(
            toolbar_positions["nicknames"][1],
            toolbar_positions["weights"][1],
            delta=1,
        )
        self.assertEqual(nickname_controls["label"].cget("text"), "Team:")
        self.assertEqual(weight_controls["label"].cget("text"), "Weights:")

    def test_weight_sliders_and_preset_button_align_across_scales(self):
        original_scale = self.app.scale_display_var.get()
        original_tab = self.app.tabview.get()
        try:
            self.app.tabview.set("Character Weights")
            for scale_label in ("100%", "125%", "150%", "200%"):
                with self.subTest(scale=scale_label):
                    self.menu._dropdown_callback(scale_label)
                    self.app.update_idletasks()

                    character_slider = self.app.weight_controls["Markus Kruber"]["weight"]
                    career_slider = self.app.weight_controls["Markus Kruber"]["classes"]["Mercenary"]
                    character_toggle = self.app.weight_controls["Markus Kruber"][
                        "weight_toggle"
                    ]
                    career_toggle = self.app.weight_controls["Markus Kruber"][
                        "class_toggle_buttons"
                    ]["Mercenary"]
                    self.assertAlmostEqual(
                        character_slider.slider.winfo_rootx(),
                        career_slider.slider.winfo_rootx(),
                        delta=1,
                    )
                    self.assertAlmostEqual(
                        character_slider.value_entry.winfo_rootx()
                        + character_slider.value_entry.winfo_width(),
                        career_slider.value_entry.winfo_rootx()
                        + career_slider.value_entry.winfo_width(),
                        delta=1,
                    )
                    self.assertAlmostEqual(
                        character_toggle.winfo_rootx(),
                        career_toggle.winfo_rootx(),
                        delta=1,
                    )

                    character_card = character_slider.master.master
                    edit_button = self.app.preset_controls["weights"]["edit_button"]
                    self.assertAlmostEqual(
                        edit_button.winfo_rootx() + edit_button.winfo_width(),
                        character_card.winfo_rootx() + character_card.winfo_width(),
                        delta=1,
                    )
        finally:
            self.menu._dropdown_callback(original_scale)
            self.app.tabview.set(original_tab)
            self.app.update_idletasks()

    def test_character_and_career_weight_toggles_and_collapsible_cards(self):
        original_tab = self.app.tabview.get()
        original_scale = self.app.scale_display_var.get()
        original_weights = self.app.get_current_weights()
        controls = self.app.weight_controls["Markus Kruber"]
        career_slider = controls["classes"]["Mercenary"]
        career_frame = controls["classes_frame"]

        try:
            self.app.tabview.set("Character Weights")
            self.menu._dropdown_callback("100%")
            self.app.update_idletasks()

            controls["weight"].set_value(37)
            controls["weight_toggle"].invoke()
            self.assertEqual(controls["weight"].get(), 0)
            self.assertEqual(controls["weight_toggle"].cget("text"), "Off")
            self.assertEqual(
                controls["weight"].slider.cget("progress_color"),
                "#8B8B95",
            )
            self.assertEqual(
                controls["weight"].slider.cget("button_color"),
                "#A0A0AA",
            )
            self.assertEqual(
                controls["weight"].value_entry.cget("text_color"),
                "#8B8B95",
            )
            self.assertEqual(
                controls["weight"].value_entry._entry.cget("fg"),
                "#8B8B95",
            )
            controls["weight_toggle"].invoke()
            self.assertEqual(controls["weight"].get(), 37)
            self.assertEqual(controls["weight"].value_entry.get(), "37")
            self.assertEqual(controls["weight_toggle"].cget("text"), "On")
            self.assertEqual(
                controls["weight"].slider.cget("progress_color"),
                "#FFD700",
            )
            self.assertEqual(
                controls["weight"].slider.cget("button_color"),
                "#FFA500",
            )
            self.assertEqual(
                controls["weight"].value_entry.cget("text_color"),
                "#FFD700",
            )
            self.assertEqual(
                controls["weight"].value_entry._entry.cget("fg"),
                "#FFD700",
            )
            controls["weight_toggle"].invoke()
            self.assertEqual(controls["weight"].get(), 0)

            career_slider.set_value(23)
            controls["class_toggle_buttons"]["Mercenary"].invoke()
            self.assertEqual(career_slider.get(), 0)
            self.assertEqual(
                controls["class_toggle_buttons"]["Mercenary"].cget("text"),
                "Off",
            )
            self.assertEqual(
                career_slider.value_entry.cget("text_color"),
                "#8B8B95",
            )
            self.assertEqual(
                career_slider.value_entry._entry.cget("fg"),
                "#8B8B95",
            )
            self.assertEqual(
                career_slider.slider.cget("progress_color"),
                "#8B8B95",
            )
            controls["class_toggle_buttons"]["Mercenary"].invoke()
            self.assertEqual(career_slider.get(), 23)
            self.assertEqual(career_slider.value_entry.get(), "23")
            self.assertEqual(
                controls["class_toggle_buttons"]["Mercenary"].cget("text"),
                "On",
            )
            self.assertEqual(
                career_slider.value_entry.cget("text_color"),
                "#FFD700",
            )
            self.assertEqual(
                career_slider.slider.cget("progress_color"),
                "#4CAF50",
            )

            controls["collapse_button"].invoke()
            self.app.update_idletasks()
            self.assertEqual(career_frame.winfo_manager(), "")
            self.assertFalse(career_slider.winfo_ismapped())
            controls["collapse_button"].invoke()
            self.app.update_idletasks()
            self.assertEqual(career_frame.winfo_manager(), "pack")
            self.assertTrue(career_slider.winfo_ismapped())
        finally:
            if career_frame.winfo_manager() != "pack":
                controls["collapse_button"].invoke()
            self.app._apply_preset("weights", original_weights)
            self.menu._dropdown_callback(original_scale)
            self.app.tabview.set(original_tab)
            self.app.update_idletasks()

    def test_reset_weights_requires_confirmation_and_preserves_saved_presets(self):
        original_weights = self.app.get_current_weights()
        preset_name = "Keep weights during reset"
        try:
            self.app.weight_controls["Kerillian"]["weight"].set_value(37)
            self.app.weight_controls["Kerillian"]["classes"]["Shade"].set_value(21)
            saved_weights = self.app.get_current_weights()
            self.assertTrue(self.app._save_current_preset("weights", preset_name))
            self.assertEqual(
                self.app.preset_controls["weights"]["status_label"].cget("text"),
                "Saved",
            )

            self.app.weight_controls["Kerillian"]["weight"].set_value(2)
            self.app.weight_controls["Kerillian"]["classes"]["Shade"].set_value(4)
            self.assertEqual(
                self.app.preset_controls["weights"]["status_label"].cget("text"),
                "Modified",
            )
            before_cancel = self.app.get_current_weights()
            reset_button = self.app.preset_controls["weights"]["reset_button"]

            with mock.patch(
                "versus_randomizer_gui_new.messagebox.askyesno",
                return_value=False,
            ) as confirm:
                reset_button.invoke()
            confirm.assert_called_once()
            self.assertEqual(self.app.get_current_weights(), before_cancel)

            with mock.patch(
                "versus_randomizer_gui_new.messagebox.askyesno",
                return_value=True,
            ) as confirm:
                reset_button.invoke()
            confirm.assert_called_once()

            expected_defaults = {
                character: {
                    "weight": data["weight"],
                    "classes": data["classes"].copy(),
                }
                for character, data in CHARACTERS.items()
            }
            self.assertEqual(self.app.get_current_weights(), expected_defaults)
            self.assertEqual(
                self.app.preset_controls["weights"]["status_label"].cget("text"),
                "Default",
            )
            self.assertEqual(
                self.app.weight_controls["Kerillian"]["weight"].value_entry.get(),
                str(CHARACTERS["Kerillian"]["weight"]),
            )
            self.assertEqual(
                self.app.weight_controls["Kerillian"]["classes"]["Shade"].value_entry.get(),
                str(CHARACTERS["Kerillian"]["classes"]["Shade"]),
            )
            self.assertEqual(self.app.preset_store.get("weights", preset_name), saved_weights)
        finally:
            self.app._apply_preset("weights", original_weights)
            self.app.preset_store.delete("weights", preset_name)
            self.app._refresh_preset_controls("weights")
            self.app.update_idletasks()

    def test_clear_nicknames_requires_confirmation_and_preserves_presets(self):
        original_names = [entry.get() for entry in self.app.player_entries]
        preset_name = "Keep names during clear"
        try:
            saved_names = ["Ranger", "Slayer", "Shade", "Wizard"]
            self.app._apply_preset("nicknames", saved_names)
            self.assertTrue(self.app._save_current_preset("nicknames", preset_name))
            self.assertEqual(
                self.app.preset_controls["nicknames"]["status_label"].cget("text"),
                "Saved",
            )
            changed_entry = self.app.player_entries[0]
            changed_entry.delete(0, tk.END)
            changed_entry.insert(0, "Changed")
            changed_entry.focus_force()
            changed_entry._entry.event_generate("<KeyRelease>", keysym="x")
            self.app.update_idletasks()
            self.assertEqual(
                self.app.preset_controls["nicknames"]["status_label"].cget("text"),
                "Modified",
            )
            before_cancel = [entry.get() for entry in self.app.player_entries]
            clear_button = self.app.preset_controls["nicknames"]["clear_button"]

            with mock.patch(
                "versus_randomizer_gui_new.messagebox.askyesno",
                return_value=False,
            ) as confirm:
                clear_button.invoke()
            confirm.assert_called_once()
            self.assertEqual([entry.get() for entry in self.app.player_entries], before_cancel)

            with mock.patch(
                "versus_randomizer_gui_new.messagebox.askyesno",
                return_value=True,
            ) as confirm:
                clear_button.invoke()
            confirm.assert_called_once()

            for entry in self.app.player_entries:
                self.assertEqual(entry.get(), "")
                self.assertEqual(entry._entry.get(), entry.cget("placeholder_text"))
            self.assertEqual(
                self.app.preset_controls["nicknames"]["status_label"].cget("text"),
                "Default",
            )
            self.assertEqual(self.app.preset_store.get("nicknames", preset_name), saved_names)
        finally:
            self.app._apply_preset("nicknames", original_names)
            self.app.preset_store.delete("nicknames", preset_name)
            self.app._refresh_preset_controls("nicknames")
            self.app.update_idletasks()

    def test_nickname_and_weight_presets_round_trip_independently(self):
        original_names = [entry.get() for entry in self.app.player_entries]
        original_weights = self.app.get_current_weights()
        try:
            names = ["Ranger", "Slayer", "Shade", "Wizard"]
            for entry, name in zip(self.app.player_entries, names):
                self.app._set_entry_text(entry, name)
            self.assertTrue(self.app._save_current_preset("nicknames", "Team A"))
            self.assertEqual(
                self.app.preset_controls["nicknames"]["status_label"].cget("text"),
                "Saved",
            )

            self.app._set_entry_text(self.app.player_entries[0], "Changed")
            self.app.preset_controls["nicknames"]["menu"]._dropdown_callback("Team A")
            self.assertEqual([entry.get() for entry in self.app.player_entries], names)
            self.assertEqual(
                self.app.preset_controls["nicknames"]["status_label"].cget("text"),
                "Saved",
            )

            self.app.weight_controls["Kerillian"]["weight"].set_value(37)
            self.app.weight_controls["Kerillian"]["classes"]["Shade"].set_value(21)
            saved_weights = self.app.get_current_weights()
            self.assertTrue(self.app._save_current_preset("weights", "Team A"))
            self.assertEqual(
                self.app.preset_controls["weights"]["status_label"].cget("text"),
                "Saved",
            )

            self.app.weight_controls["Kerillian"]["weight"].set_value(2)
            self.app.weight_controls["Kerillian"]["classes"]["Shade"].set_value(4)
            self.assertEqual(
                self.app.preset_controls["weights"]["status_label"].cget("text"),
                "Modified",
            )
            self.app.preset_controls["weights"]["menu"]._dropdown_callback("Team A")
            self.assertEqual(self.app.get_current_weights(), saved_weights)
            self.assertEqual(
                self.app.preset_controls["weights"]["status_label"].cget("text"),
                "Saved",
            )
            self.assertEqual(
                self.app.weight_controls["Kerillian"]["weight"].value_entry.get(),
                "37",
            )
            self.assertEqual(
                self.app.weight_controls["Kerillian"]["classes"]["Shade"].value_entry.get(),
                "21",
            )

            self.app._set_entry_text(self.app.player_entries[0], "Changed again")
            self.app.weight_controls["Kerillian"]["weight"].set_value(2)
            self.app.weight_controls["Kerillian"]["classes"]["Shade"].set_value(4)
            self.app.preset_store = PresetStore(self.app.preset_store.path)
            self.app._restore_saved_presets()
            self.assertEqual([entry.get() for entry in self.app.player_entries], names)
            self.assertEqual(self.app.get_current_weights(), saved_weights)
            self.assertEqual(
                self.app.preset_controls["nicknames"]["status_label"].cget("text"),
                "Saved",
            )
            self.assertEqual(
                self.app.preset_controls["weights"]["status_label"].cget("text"),
                "Saved",
            )

            self.assertEqual(self.app.preset_store.list_names("nicknames"), ["Team A"])
            self.assertEqual(self.app.preset_store.list_names("weights"), ["Team A"])
            self.assertEqual(self.app.preset_store.get_last_selected("nicknames"), "Team A")
            self.assertEqual(self.app.preset_store.get_last_selected("weights"), "Team A")
        finally:
            self.app._apply_preset("nicknames", original_names)
            self.app._apply_preset("weights", original_weights)
            self.app.preset_store.delete("nicknames", "Team A")
            self.app.preset_store.delete("weights", "Team A")
            self.app._refresh_preset_controls("nicknames")
            self.app._refresh_preset_controls("weights")
            self.app.update_idletasks()

    def test_edit_dialog_renames_and_overwrites_configuration(self):
        original_names = [entry.get() for entry in self.app.player_entries]
        try:
            self.app.preset_store.save("nicknames", "Original", ["Stored", "", "", ""])
            self.app._refresh_preset_controls("nicknames", selected="Original")
            for entry, name in zip(
                self.app.player_entries,
                ["Updated", "Player 2", "Player 3", "Player 4"],
            ):
                self.app._set_entry_text(entry, name)

            dialog = self.app._show_edit_preset_dialog("nicknames")
            self.app.update_idletasks()
            name_entry = next(
                widget for widget in descendants(dialog)
                if isinstance(widget, ctk.CTkEntry)
            )
            buttons = [
                widget for widget in descendants(dialog)
                if isinstance(widget, ctk.CTkButton)
            ]
            self.assertEqual(name_entry.get(), "Original")
            self.assertEqual([button.cget("text") for button in buttons], ["Overwrite", "Delete"])

            name_entry.delete(0, tk.END)
            name_entry.insert(0, "Renamed")
            buttons[0].invoke()
            self.app.update_idletasks()

            self.assertEqual(self.app.preset_store.list_names("nicknames"), ["Renamed"])
            self.assertEqual(
                self.app.preset_store.get("nicknames", "Renamed"),
                ["Updated", "Player 2", "Player 3", "Player 4"],
            )
            self.assertEqual(self.app.preset_store.get_last_selected("nicknames"), "Renamed")
        finally:
            self.app.preset_store.delete("nicknames", "Original")
            self.app.preset_store.delete("nicknames", "Renamed")
            self.app._apply_preset("nicknames", original_names)
            self.app._refresh_preset_controls("nicknames")
            self.app.update_idletasks()

    def test_initial_window_and_scale_menu_fit(self):
        window_scale = ctk.ScalingTracker.get_window_scaling(self.app)
        self.assertEqual(self.app.winfo_width(), round(860 * window_scale))
        self.assertEqual(self.app.winfo_height(), round(550 * window_scale))
        self.assert_header_fits()
        self.assertTrue(all(label.cget("text") == "—" for label in self.app.result_labels))

        ready = tk.BooleanVar(master=self.app)
        self.app.after(1100, lambda: ready.set(True))
        self.app.wait_variable(ready)
        try:
            for width, height in ((860, 550), (1200, 650)):
                with self.subTest(width=width):
                    self.app.geometry(f"{width}x{height}")
                    self.app.update_idletasks()
                    self.assertEqual(self.app.winfo_width(), round(width * window_scale))
                    self.assert_header_fits()
                    self.assert_results_aligned()
        finally:
            self.app.geometry("860x550")
            self.app.update_idletasks()

    def test_compact_team_setup_is_centered_and_fits_minimum_window(self):
        original_tab = self.app.tabview.get()
        original_scale = self.app.scale_display_var.get()
        original_geometry = self.app.geometry()

        try:
            self.menu._dropdown_callback("100%")
            self.app.tabview.set("Team Setup")
            self.app.geometry("820x520")
            self.app.update_idletasks()

            content = self.app.team_content_frame
            container = self.app.team_container
            self.assertAlmostEqual(
                content.winfo_rooty() + content.winfo_height() / 2,
                container.winfo_rooty() + container.winfo_height() / 2,
                delta=1,
            )

            title = self.label("Player Names (up to 4)")
            header_frame = title.master
            players_frame = header_frame.master
            self.assertAlmostEqual(
                header_frame.winfo_rootx() + header_frame.winfo_width() / 2,
                players_frame.winfo_rootx() + players_frame.winfo_width() / 2,
                delta=1,
            )

            for index in range(4):
                row = self.label(f"Player {index + 1}:").master
                player_frame = row.master
                self.assertAlmostEqual(
                    row.winfo_rootx() + row.winfo_width() / 2,
                    player_frame.winfo_rootx() + player_frame.winfo_width() / 2,
                    delta=1,
                )

            visible_fields = [
                widget for widget in descendants(self.app.tabview.tab("Team Setup"))
                if isinstance(widget, ctk.CTkEntry)
            ] + self.app.result_labels + self.app.team_a_lock_buttons + self.app.team_a_reroll_buttons
            visible_fields.append(next(
                widget for widget in descendants(self.app.tabview.tab("Team Setup"))
                if isinstance(widget, ctk.CTkButton)
                and widget.cget("text") == "Randomize Careers"
            ))
            canvas_left = self.app.team_canvas.winfo_rootx()
            canvas_right = canvas_left + self.app.team_canvas.winfo_width()
            for widget in visible_fields:
                self.assertGreaterEqual(widget.winfo_rootx(), self.app.winfo_rootx())
                self.assertLessEqual(
                    widget.winfo_rootx() + widget.winfo_width(),
                    self.app.winfo_rootx() + self.app.winfo_width(),
                )
                self.assertGreaterEqual(widget.winfo_rootx(), canvas_left)
                self.assertLessEqual(
                    widget.winfo_rootx() + widget.winfo_width(),
                    canvas_right,
                )
                self.assertLessEqual(
                    widget.winfo_rooty() + widget.winfo_height(),
                    self.app.winfo_rooty() + self.app.winfo_height(),
                )
        finally:
            self.menu._dropdown_callback(original_scale)
            self.app.geometry(original_geometry)
            self.app.tabview.set(original_tab)
            self.app.update_idletasks()

    def test_compact_weight_layout_shows_third_character_header(self):
        original_tab = self.app.tabview.get()
        original_scale = self.app.scale_display_var.get()
        original_geometry = self.app.geometry()

        try:
            self.menu._dropdown_callback("200%")
            self.app.tabview.set("Character Weights")
            self.app.geometry("860x550")
            self.app.update_idletasks()

            character_header = self.app.weight_controls["Kerillian"]["weight"].master
            viewport = self.app.weight_scroll_frame._parent_canvas
            viewport_bottom = viewport.winfo_rooty() + viewport.winfo_height()
            header_bottom = character_header.winfo_rooty() + character_header.winfo_height()
            self.assertLessEqual(header_bottom, viewport_bottom)
        finally:
            self.menu._dropdown_callback(original_scale)
            self.app.geometry(original_geometry)
            self.app.tabview.set(original_tab)
            self.app.update_idletasks()

    def test_longest_randomized_result_preserves_field_alignment(self):
        self.app.tabview.set("Team Setup")
        self.app.update_idletasks()
        native_label = self.app.result_labels[0]._label
        font = native_label.cget("font")
        character, career = max(
            (
                (name, class_name)
                for name, data in CHARACTERS.items()
                for class_name in (*data["classes"], "None")
            ),
            key=lambda result: int(
                self.app.tk.call("font", "measure", font, f"{result[0]} - {result[1]}")
            ),
        )
        original_players = [entry.get() for entry in self.app.player_entries]
        original_results = [
            (label.cget("text"), label.cget("text_color")) for label in self.app.result_labels
        ]
        try:
            for entry in self.app.player_entries:
                self.app._set_entry_text(entry, "")
            self.app._set_entry_text(self.app.player_entries[0], "Player")
            with mock.patch.object(
                self.app, "perform_randomization",
                return_value=[("Player", character, career)],
            ):
                self.app.randomize()
            self.app.update_idletasks()

            expected = f"{character} - {career}"
            self.assertEqual(self.app.result_labels[0].cget("text"), expected)
            self.assertEqual(len({label.winfo_width() for label in self.app.result_labels}), 1)
            self.assertGreaterEqual(
                native_label.winfo_width(),
                int(self.app.tk.call("font", "measure", font, expected)),
            )
            self.assert_results_aligned()
        finally:
            self.app._apply_preset("nicknames", original_players)
            for label, (text, color) in zip(self.app.result_labels, original_results):
                label.configure(text=text, text_color=color)
            self.app.update_idletasks()

    def test_result_fields_fit_every_career_and_align_with_header(self):
        self.app.tabview.set("Team Setup")
        self.app.geometry("860x550")
        self.app.update()
        possible_results = [
            f"{character} - {career}"
            for character, data in CHARACTERS.items()
            for career in (*data["classes"], "None")
        ]

        try:
            for option in ("100%", "125%", "150%", "200%"):
                with self.subTest(scale=option):
                    self.menu._dropdown_callback(option)
                    for label in self.app.result_labels:
                        label.configure(text="")
                    self.app.update_idletasks()

                    native_label = self.app.result_labels[0]._label
                    font = native_label.cget("font")

                    def measure(text):
                        return int(self.app.tk.call("font", "measure", font, text))

                    longest = max(possible_results, key=measure)
                    text_width = measure(longest)
                    scale = ctk.ScalingTracker.get_widget_scaling(self.app)
                    widths = [label.winfo_width() for label in self.app.result_labels]
                    expected_width = int(
                        (self.app.result_labels[0].cget("font").measure("0" * 37) + 24) * scale
                    )
                    self.assertEqual(len(set(widths)), 1)
                    self.assertEqual(widths[0], expected_width)
                    self.assert_results_aligned()

                    for index, label in enumerate(self.app.result_labels):
                        padding = 2 * round(label.cget("corner_radius") * scale)
                        self.assertGreaterEqual(label.winfo_width(), text_width + padding)
                        self.assertLessEqual(
                            label.winfo_rootx() + label.winfo_width(),
                            self.app.winfo_rootx() + self.app.winfo_width(),
                        )
                        label.configure(text=longest if index == 0 else possible_results[index])

                    self.app.update_idletasks()
                    for label, width in zip(self.app.result_labels, widths):
                        self.assertEqual(label.winfo_width(), width)
                        self.assertGreaterEqual(label._label.winfo_width(), measure(label.cget("text")))
        finally:
            self.menu._dropdown_callback("100%")
            ready = tk.BooleanVar(master=self.app)
            self.app.after(1100, lambda: ready.set(True))
            self.app.wait_variable(ready)
            self.app.geometry("860x550")
            self.app.update_idletasks()

    def test_scale_changes_rendered_fonts_and_preserves_state(self):
        player_entry = next(
            widget for widget in descendants(self.app.tabview.tab("Team Setup"))
            if isinstance(widget, ctk.CTkEntry)
        )
        button = next(
            widget for widget in self.widgets
            if isinstance(widget, ctk.CTkButton)
            and widget.cget("text") == "Randomize Careers"
        )
        tab_button = self.app.tabview._segmented_button._buttons_dict["Team Setup"]
        native_widgets = (
            self.label("Vermintide 2 - Career Randomizer")._label,
            self.label("Player 1:")._label,
            self.label("Witch Hunter Captain")._label,
            self.app.credits_button._text_label,
            player_entry._entry,
            button._text_label,
            tab_button._text_label,
            self.menu._text_label,
            self.menu._dropdown_menu,
        )
        baseline_fonts = [self.font_pixels(widget) for widget in native_widgets]
        baseline_entry_width = player_entry.winfo_reqwidth()

        self.app._set_entry_text(self.app.player_entries[0], "Player")
        self.app.weight_entries["Kerillian"]["weight"].set(17)
        self.app.result_labels[0].configure(text="Kerillian - Shade")
        self.app.tabview.set("Character Weights")

        for label, scale in (("125%", 1.25), ("150%", 1.5), ("200%", 2.0), ("100%", 1.0)):
            with self.subTest(scale=label):
                self.menu._dropdown_callback(label)
                self.app.update_idletasks()
                self.assertEqual(self.app.scale_display_var.get(), label)
                for widget, baseline in zip(native_widgets, baseline_fonts):
                    self.assertEqual(self.font_pixels(widget), round(baseline * scale))
                self.assertEqual(player_entry.winfo_reqwidth(), int(baseline_entry_width * scale))
                self.assert_header_fits()
                self.assertEqual(self.app.player_entries[0].get(), "Player")
                self.assertEqual(self.app.weight_entries["Kerillian"]["weight"].get(), 17)
                self.assertEqual(self.app.result_labels[0].cget("text"), "Kerillian - Shade")
                self.assertEqual(self.app.tabview.get(), "Character Weights")

    def test_scale_is_not_multiplied_by_system_dpi_twice(self):
        title = self.label("Vermintide 2 - Career Randomizer")._label
        with mock.patch.dict(ctk.ScalingTracker.window_dpi_scaling_dict, {self.app: 2.0}):
            self.menu._dropdown_callback("100%")
            baseline = self.font_pixels(title)
            self.menu._dropdown_callback("200%")
            self.app.update_idletasks()
            self.assertEqual(ctk.ScalingTracker.get_widget_scaling(self.app), 2.0)
            self.assertEqual(ctk.ScalingTracker.get_window_scaling(self.app), 2.0)
            self.assertEqual(self.font_pixels(title), baseline * 2)

        self.menu._dropdown_callback("100%")
        self.app.update_idletasks()

    def test_mouse_wheel_over_weight_slider_scrolls_list_without_changing_value(self):
        self.app.tabview.set("Character Weights")
        self.app.update_idletasks()
        slider = self.app.weight_controls["Markus Kruber"]["classes"]["Mercenary"].slider
        original_value = slider.get()
        scroll_canvas = self.app.weight_scroll_frame._parent_canvas
        scroll_canvas.yview_moveto(0)
        self.app.update_idletasks()
        initial_y = scroll_canvas.yview()[0]

        slider._canvas.event_generate("<Button-5>", x=10, y=5)
        self.app.update()
        scrolled_y = scroll_canvas.yview()[0]

        self.assertGreater(scrolled_y, initial_y)
        slider._canvas.event_generate("<Button-4>", x=10, y=5)
        self.app.update()
        self.assertLess(scroll_canvas.yview()[0], scrolled_y)
        self.assertEqual(slider.get(), original_value)

    def test_character_and_career_icons_render_and_scale_without_clipping(self):
        original_tab = self.app.tabview.get()
        original_scale = self.app.scale_display_var.get()
        try:
            self.app.tabview.set("Character Weights")
            self.menu._dropdown_callback("100%")
            self.app.update_idletasks()

            for char_name, data in CHARACTERS.items():
                char_label = self.label(char_name)
                self.assertIsInstance(char_label.cget("image"), ctk.CTkImage)
                self.assertEqual(char_label.cget("compound"), "left")
                self.assertTrue(char_label._label.cget("image"))
                self.assertGreaterEqual(
                    char_label.winfo_width(),
                    char_label._label.winfo_reqwidth(),
                )

                for cls_name in data["classes"]:
                    cls_label = self.app.weight_controls[char_name]["classes"][cls_name].label
                    self.assertIsInstance(cls_label.cget("image"), ctk.CTkImage)
                    self.assertEqual(cls_label.cget("compound"), "left")
                    self.assertTrue(cls_label._label.cget("image"))
                    self.assertGreaterEqual(
                        cls_label.winfo_width(),
                        cls_label._label.winfo_reqwidth(),
                    )

            sample_label = self.app.weight_controls["Sienna Fuegonasus"]["classes"]["Necromancer"].label
            image_100 = sample_label._label.cget("image")
            width_100 = int(self.app.tk.call("image", "width", image_100))
            height_100 = int(self.app.tk.call("image", "height", image_100))

            self.menu._dropdown_callback("200%")
            self.app.update_idletasks()
            image_200 = sample_label._label.cget("image")
            width_200 = int(self.app.tk.call("image", "width", image_200))
            height_200 = int(self.app.tk.call("image", "height", image_200))

            self.assertEqual(width_200, width_100 * 2)
            self.assertEqual(height_200, height_100 * 2)
        finally:
            self.menu._dropdown_callback(original_scale)
            self.app.tabview.set(original_tab)
            self.app.update_idletasks()

    def test_randomized_results_show_career_icons_and_clear_on_reset(self):
        original_players = [entry.get() for entry in self.app.player_entries]
        original_results = [
            (label.cget("text"), label.cget("text_color"), label.cget("image"))
            for label in self.app.result_labels
        ]
        try:
            for index, name in enumerate(["P1", "P2", "", ""]):
                self.app._set_entry_text(self.app.player_entries[index], name)

            with mock.patch.object(
                self.app,
                "perform_randomization",
                return_value=[
                    ("P1", "Kerillian", "Sister of the Thorn"),
                    ("P2", "Markus Kruber", "None"),
                ],
            ):
                self.app.randomize()
            self.app.update_idletasks()

            self.assertIsNotNone(self.app.result_labels[0].cget("image"))
            self.assertTrue(self.app.result_labels[0]._label.cget("image"))
            self.assertIsNotNone(self.app.result_labels[1].cget("image"))
            self.assertTrue(self.app.result_labels[1]._label.cget("image"))
            self.assertEqual(self.app.result_labels[2].cget("text"), "—")
            self.assertEqual(self.app.result_labels[2]._label.cget("image"), "")

            self.app._set_entry_text(self.app.player_entries[1], "")
            with mock.patch.object(
                self.app,
                "perform_randomization",
                return_value=[("P1", "Bardin Goreksson", "Slayer")],
            ):
                self.app.randomize()
            self.app.update_idletasks()

            self.assertTrue(self.app.result_labels[0]._label.cget("image"))
            self.assertEqual(self.app.result_labels[1].cget("text"), "—")
            self.assertIsNone(self.app.result_labels[1].cget("image"))
            self.assertEqual(self.app.result_labels[1]._label.cget("image"), "")
        finally:
            self.app._apply_preset("nicknames", original_players)
            for label, (text, color, icon) in zip(self.app.result_labels, original_results):
                self.app._set_result_label(label, text, color, icon=icon)
            self.app.update_idletasks()

    def test_versus_mode_toggles_eight_slots_scroll_and_preserves_team_b_names(self):
        original_mode = self.app.team_mode_var.get()
        original_team_b = self.app._get_team_b_names()
        original_geometry = self.app.geometry()
        try:
            self.app.tabview.set("Team Setup")
            self.app.geometry("860x550")
            self.app._set_team_mode("2 Teams (Versus)")
            self.app.update()

            self.assertEqual(self.app.team_a_heading_label.cget("text"), "Team A (up to 4)")
            self.assertEqual(len(self.app.team_b_player_entries), 4)
            self.assertEqual(len(self.app.team_b_result_labels), 4)
            self.assertIsNotNone(self.app._balance_checkbox)
            self.assertEqual(self.app.team_scrollbar.winfo_manager(), "grid")

            canvas_left = self.app.team_canvas.winfo_rootx()
            canvas_right = canvas_left + self.app.team_canvas.winfo_width()
            for button in (
                *self.app.team_a_lock_buttons,
                *self.app.team_a_reroll_buttons,
                *self.app.team_b_lock_buttons,
                *self.app.team_b_reroll_buttons,
            ):
                self.assertGreaterEqual(button.winfo_rootx(), canvas_left)
                self.assertLessEqual(
                    button.winfo_rootx() + button.winfo_width(),
                    canvas_right,
                )

            labels = [
                widget.cget("text")
                for widget in descendants(self.app.team_content_frame)
                if isinstance(widget, ctk.CTkLabel)
            ]
            self.assertIn("Team B (up to 4)", labels)
            for idx in range(5, 9):
                self.assertIn(f"Player {idx}:", labels)

            self.app._set_entry_text(self.app.team_b_player_entries[0], "Mike")
            self.app._set_entry_text(self.app.team_b_player_entries[3], "Szymon")

            self.app._set_team_mode("1 Team")
            self.app.update()
            self.assertEqual(
                self.app.team_a_heading_label.cget("text"),
                "Player Names (up to 4)",
            )
            self.assertEqual(self.app.team_b_player_entries, [])
            self.assertEqual(self.app.team_scrollbar.winfo_manager(), "")

            self.app._set_team_mode("2 Teams (Versus)")
            self.app.update()
            self.assertEqual(self.app.team_b_player_entries[0].get(), "Mike")
            self.assertEqual(self.app.team_b_player_entries[3].get(), "Szymon")
        finally:
            self.app._set_team_mode(original_mode)
            self.app._team_b_names = original_team_b
            self.app.geometry(original_geometry)
            self.app.update_idletasks()

    def test_versus_mode_saves_and_restores_eight_player_presets(self):
        original_mode = self.app.team_mode_var.get()
        original_team_a = [entry.get() for entry in self.app.player_entries]
        original_team_b = self.app._get_team_b_names()
        eight_names = ["A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4"]
        four_names = ["OnlyA1", "OnlyA2", "", ""]
        try:
            self.app._set_team_mode("2 Teams (Versus)")
            for entry, name in zip(
                (*self.app.player_entries, *self.app.team_b_player_entries),
                eight_names,
            ):
                self.app._set_entry_text(entry, name)

            self.assertTrue(self.app._save_current_preset("nicknames", "Versus 4v4"))
            self.assertTrue(self.app._save_current_preset("nicknames", "Single 4"))
            self.assertEqual(
                self.app.preset_store.get("nicknames", "Versus 4v4"),
                eight_names,
            )

            with mock.patch(
                "versus_randomizer_gui_new.messagebox.askyesno",
                return_value=True,
            ):
                self.app.preset_controls["nicknames"]["clear_button"].invoke()
            self.assertEqual(
                [entry.get() for entry in (*self.app.player_entries, *self.app.team_b_player_entries)],
                [""] * 8,
            )
            self.assertEqual(
                self.app.preset_controls["nicknames"]["status_label"].cget("text"),
                "Default",
            )

            self.app._set_team_mode("1 Team")
            self.app.preset_controls["nicknames"]["menu"]._dropdown_callback("Versus 4v4")
            self.assertEqual(self.app.team_mode_var.get(), "2 Teams (Versus)")
            self.assertEqual(
                [entry.get() for entry in (*self.app.player_entries, *self.app.team_b_player_entries)],
                eight_names,
            )
            self.assertEqual(
                self.app.preset_controls["nicknames"]["status_label"].cget("text"),
                "Saved",
            )

            self.app.preset_store.save("nicknames", "Single 4", four_names, overwrite=True)
            self.app.preset_controls["nicknames"]["menu"]._dropdown_callback("Single 4")
            self.assertEqual(
                [entry.get() for entry in self.app.player_entries],
                four_names,
            )
            self.assertEqual(
                [entry.get() for entry in self.app.team_b_player_entries],
                ["", "", "", ""],
            )
        finally:
            self.app.preset_store.delete("nicknames", "Versus 4v4")
            self.app.preset_store.delete("nicknames", "Single 4")
            self.app._set_team_mode(original_mode)
            self.app._apply_preset("nicknames", original_team_a)
            self.app._team_b_names = original_team_b
            self.app._refresh_preset_controls("nicknames")
            self.app.update_idletasks()

    def test_versus_randomization_balances_team_strength_and_is_deterministic(self):
        original_mode = self.app.team_mode_var.get()
        original_team_a = [entry.get() for entry in self.app.player_entries]
        original_team_b = self.app._get_team_b_names()
        original_balance = self.app.balance_strength_var.get()
        original_results = [
            (label.cget("text"), label.cget("text_color"), label.cget("image"))
            for label in self.app.result_labels
        ]
        try:
            team_a = ["A1", "A2", "A3", "A4"]
            team_b = ["B1", "B2", "B3", "B4"]
            for seed in (1, 7, 42, 99):
                roll_1 = self.app.perform_versus_randomization(
                    team_a,
                    team_b,
                    seed=seed,
                    balance_strength=True,
                )
                roll_2 = self.app.perform_versus_randomization(
                    team_a,
                    team_b,
                    seed=seed,
                    balance_strength=True,
                )
                self.assertEqual(roll_1, roll_2)
                res_a, res_b = roll_1
                self.assertEqual(len({char for _, char, _ in res_a}), 4)
                self.assertEqual(len({char for _, char, _ in res_b}), 4)
                for _, char, cls in (*res_a, *res_b):
                    self.assertGreater(CHARACTERS[char]["classes"][cls], 0)
                self.assertLessEqual(
                    abs(team_strength(res_a) - team_strength(res_b)),
                    1,
                )

            self.app._set_team_mode("2 Teams (Versus)")
            for entry, name in zip(self.app.player_entries, team_a):
                self.app._set_entry_text(entry, name)
            for entry, name in zip(self.app.team_b_player_entries, team_b):
                self.app._set_entry_text(entry, name)
            self.app.balance_strength_var.set(True)

            self.randomize_with_seed(42)
            self.app.update_idletasks()

            for label in (*self.app.result_labels, *self.app.team_b_result_labels):
                self.assertNotEqual(label.cget("text"), "—")
                self.assertTrue(label._label.cget("image"))
            summary = self.app._strength_summary_label.cget("text")
            self.assertIn("Team A Power:", summary)
            self.assertIn("Team B Power:", summary)
            self.assertIn("Balanced", summary)
        finally:
            self.app._set_team_mode(original_mode)
            self.app._apply_preset("nicknames", original_team_a)
            self.app._team_b_names = original_team_b
            self.app._team_b_results = [None, None, None, None]
            self.app._strength_summary_text = None
            self.app.balance_strength_var.set(original_balance)
            for label, (text, color, icon) in zip(self.app.result_labels, original_results):
                self.app._set_result_label(label, text, color, icon=icon)
            self.app.update_idletasks()

    def test_career_strength_range_is_one_to_ten_and_legacy_zero_is_normalized(self):
        controls = self.app.preset_controls["strengths"]
        original_strengths = self.app.get_current_strengths()
        original_preset_name = controls["variable"].get()
        original_selected = self.app.preset_store.get_last_selected("strengths")
        original_baseline = self.app._preset_status_baselines["strengths"]
        original_baseline_state = self.app._preset_status_baseline_states["strengths"]
        preset_name = "Legacy zero strength"
        legacy_strengths = dict(CAREER_STRENGTH)
        legacy_strengths["Mercenary"] = 0

        try:
            self.assertEqual(CAREER_STRENGTH_MIN, 1)
            for slider in self.app.strength_controls.values():
                self.assertEqual(slider.from_, 1)
                self.assertEqual(slider.to, 10)

            with self.assertRaisesRegex(ValueError, "from 1 to 10"):
                self.app._apply_preset("strengths", legacy_strengths)

            self.app.preset_store.save("strengths", preset_name, legacy_strengths)
            self.app._refresh_preset_controls("strengths", selected=preset_name)
            self.assertTrue(
                self.app._load_selected_preset("strengths", preset_name)
            )
            self.assertEqual(self.app.strength_entries["Mercenary"].get(), 1)
            self.assertEqual(controls["status_label"].cget("text"), "Modified")
        finally:
            self.app.preset_store.delete("strengths", preset_name)
            self.app.preset_store.mark_selected("strengths", original_selected)
            self.app._apply_preset("strengths", original_strengths)
            self.app._refresh_preset_controls(
                "strengths",
                selected=original_preset_name,
            )
            self.app._preset_status_baselines["strengths"] = original_baseline
            self.app._preset_status_baseline_states["strengths"] = original_baseline_state
            self.app._update_preset_status("strengths")
            self.app.update_idletasks()

    def test_default_career_strengths_match_supplied_tierlist(self):
        expected_strengths = {
            "Mercenary": 10,
            "Huntsman": 8,
            "Foot Knight": 2,
            "Grail Knight": 6,
            "Ranger Veteran": 4,
            "Ironbreaker": 8,
            "Slayer": 10,
            "Outcast Engineer": 10,
            "Waystalker": 8,
            "Handmaiden": 8,
            "Shade": 4,
            "Sister of the Thorn": 6,
            "Witch Hunter Captain": 6,
            "Bounty Hunter": 8,
            "Zealot": 6,
            "Warrior Priest": 8,
            "Battle Wizard": 8,
            "Pyromancer": 6,
            "Unchained": 1,
            "Necromancer": 4,
        }

        self.assertEqual(CAREER_STRENGTH, expected_strengths)

    def test_career_strength_menu_has_default_preset_and_custom_round_trip(self):
        original_tab = self.app.tabview.get()
        original_mode = self.app.team_mode_var.get()
        original_strengths = self.app.get_current_strengths()
        original_team_a = [entry.get() for entry in self.app.player_entries]
        original_team_b = self.app._get_team_b_names()
        original_results = [
            (label.cget("text"), label.cget("text_color"), label.cget("image"))
            for label in self.app.result_labels
        ]
        try:
            self.assertIn("Career Strength", self.app.tabview._name_list)
            self.app._set_team_mode("2 Teams (Versus)")
            self.app.update_idletasks()
            self.assertIsNotNone(self.app._strength_menu_button)
            self.app._strength_menu_button.invoke()
            self.app.update_idletasks()
            self.assertEqual(self.app.tabview.get(), "Career Strength")

            controls = self.app.preset_controls["strengths"]
            self.assertEqual(controls["label"].cget("text"), "Strength:")
            self.assertEqual(controls["menu"].cget("state"), "normal")
            self.assertEqual(controls["variable"].get(), "Default")
            self.assertEqual(controls["status_label"].cget("text"), "Default")
            self.assertEqual(controls["edit_button"].cget("state"), "disabled")
            self.assertEqual(self.app.get_current_strengths(), CAREER_STRENGTH)

            # Custom edit marks status as Modified
            self.app.strength_controls["Huntsman"].set_value(9)
            self.app.strength_controls["Mercenary"].set_value(1)
            self.app.update_idletasks()
            self.assertEqual(controls["status_label"].cget("text"), "Modified")
            self.assertEqual(self.app.strength_controls["Huntsman"].value_entry.get(), "9")

            # Reserved built-in 'Default' name cannot be overwritten as a custom preset
            with mock.patch("versus_randomizer_gui_new.messagebox.showerror") as error_box:
                self.assertFalse(self.app._save_current_preset("strengths", "Default"))
            error_box.assert_called_once()

            # Save custom preset, verify Saved status and enabled Edit button
            self.assertTrue(self.app._save_current_preset("strengths", "Custom Meta"))
            saved_strengths = self.app.get_current_strengths()
            self.assertEqual(controls["variable"].get(), "Custom Meta")
            self.assertEqual(controls["status_label"].cget("text"), "Saved")
            self.assertEqual(controls["edit_button"].cget("state"), "normal")
            self.assertEqual(
                controls["menu"].cget("values"),
                ["Default", "Custom Meta"],
            )

            # Switch back to built-in Default preset via dropdown
            controls["menu"]._dropdown_callback("Default")
            self.app.update_idletasks()
            self.assertEqual(controls["variable"].get(), "Default")
            self.assertEqual(controls["status_label"].cget("text"), "Default")
            self.assertEqual(controls["edit_button"].cget("state"), "disabled")
            self.assertEqual(self.app.get_current_strengths(), CAREER_STRENGTH)
            self.assertIsNone(self.app.preset_store.get_last_selected("strengths"))

            # Reload saved preset and verify persistence across restart
            controls["menu"]._dropdown_callback("Custom Meta")
            self.app.update_idletasks()
            self.assertEqual(self.app.get_current_strengths(), saved_strengths)
            self.app.strength_controls["Huntsman"].set_value(2)
            self.app.preset_store = PresetStore(self.app.preset_store.path)
            self.app._restore_saved_presets()
            self.assertEqual(self.app.get_current_strengths(), saved_strengths)
            self.assertEqual(controls["variable"].get(), "Custom Meta")
            self.assertEqual(controls["status_label"].cget("text"), "Saved")

            # Versus randomization uses the custom strength ratings
            self.app._set_team_mode("2 Teams (Versus)")
            for entry, name in zip(self.app.player_entries, ["A1", "A2", "A3", "A4"]):
                self.app._set_entry_text(entry, name)
            for entry, name in zip(self.app.team_b_player_entries, ["B1", "B2", "B3", "B4"]):
                self.app._set_entry_text(entry, name)
            self.randomize_with_seed(42)
            self.app.update_idletasks()

            expected_a, expected_b = self.app.perform_versus_randomization(
                ["A1", "A2", "A3", "A4"],
                ["B1", "B2", "B3", "B4"],
                seed=42,
                weights=self.app.get_current_weights(),
                balance_strength=self.app.balance_strength_var.get(),
                strengths=saved_strengths,
            )
            expected_power_a = team_strength(expected_a, strengths=saved_strengths)
            expected_power_b = team_strength(expected_b, strengths=saved_strengths)
            summary = self.app._strength_summary_label.cget("text")
            self.assertIn(f"Team A Power: {expected_power_a}", summary)
            self.assertIn(f"Team B Power: {expected_power_b}", summary)

            # Reset restores defaults and selects Default preset without deleting saved presets
            with mock.patch(
                "versus_randomizer_gui_new.messagebox.askyesno",
                return_value=True,
            ):
                controls["reset_button"].invoke()
            self.assertEqual(controls["variable"].get(), "Default")
            self.assertEqual(controls["status_label"].cget("text"), "Default")
            self.assertEqual(self.app.get_current_strengths(), CAREER_STRENGTH)
            self.assertEqual(
                self.app.preset_store.get("strengths", "Custom Meta"),
                saved_strengths,
            )

            # Alignment check for Career Strength preset bar
            self.app.tabview.set("Career Strength")
            self.app.update_idletasks()
            sample_card = self.app.strength_controls["Mercenary"].master.master.master
            edit_button = controls["edit_button"]
            self.assertAlmostEqual(
                edit_button.winfo_rootx() + edit_button.winfo_width(),
                sample_card.winfo_rootx() + sample_card.winfo_width(),
                delta=1,
            )
        finally:
            self.app.preset_store.delete("strengths", "Custom Meta")
            self.app._apply_preset("strengths", original_strengths)
            self.app._refresh_preset_controls("strengths", selected="Default")
            self.app._set_preset_status_baseline("strengths", "Default", CAREER_STRENGTH)
            self.app._set_team_mode(original_mode)
            self.app._apply_preset("nicknames", original_team_a)
            self.app._team_b_names = original_team_b
            self.app._team_b_results = [None, None, None, None]
            self.app._strength_summary_text = None
            for label, (text, color, icon) in zip(self.app.result_labels, original_results):
                self.app._set_result_label(label, text, color, icon=icon)
            self.app.tabview.set(original_tab)
            self.app.update_idletasks()

    def test_seed_is_generated_and_seed_input_controls_are_removed(self):
        original_mode = self.app.team_mode_var.get()
        original_team_a = [entry.get() for entry in self.app.player_entries]
        original_last_seed = self.app._last_used_seed
        original_roll_state = self.app._last_roll_state
        original_copy_state = self.app.copy_results_button.cget("state")
        original_results = [
            (label.cget("text"), label.cget("text_color"), label.cget("image"))
            for label in self.app.result_labels
        ]
        try:
            self.app._set_team_mode("1 Team")
            self.app._update_used_seed_display(None)
            self.app._last_roll_state = None
            self.app.copy_results_button.configure(state="disabled")
            self.assertEqual(self.app.used_seed_label.cget("text"), "Used seed: —")
            self.assertEqual(self.app.copy_results_button.cget("state"), "disabled")

            for entry, name in zip(self.app.player_entries, ["P1", "P2", "P3", ""]):
                self.app._set_entry_text(entry, name)

            with mock.patch(
                "versus_randomizer_gui_new.random.SystemRandom"
            ) as system_random:
                system_random.return_value.randint.side_effect = [7654321, 1234567]
                self.app.randomize()
                self.app.update_idletasks()

                self.assertEqual(self.app._last_used_seed, 7654321)
                self.assertEqual(
                    self.app.used_seed_label.cget("text"),
                    "Used seed: 7654321",
                )
                self.assertEqual(self.app.copy_results_button.cget("state"), "normal")
                self.app.randomize()
                self.app.update_idletasks()
                self.assertEqual(self.app._last_used_seed, 1234567)
                self.assertEqual(
                    self.app.used_seed_label.cget("text"),
                    "Used seed: 1234567",
                )

            team_tab_widgets = list(descendants(self.app.tabview.tab("Team Setup")))
            self.assertFalse(any(
                isinstance(widget, ctk.CTkEntry)
                and widget.cget("placeholder_text") == "Leave empty for random"
                for widget in team_tab_widgets
            ))
            self.assertFalse(any(
                isinstance(widget, ctk.CTkButton)
                and widget.cget("text") in {"Use Seed", "Reroll"}
                for widget in team_tab_widgets
            ))
        finally:
            self.app._set_team_mode(original_mode)
            self.app._apply_preset("nicknames", original_team_a)
            self.app._last_roll_state = original_roll_state
            self.app._update_used_seed_display(original_last_seed)
            self.app.copy_results_button.configure(state=original_copy_state)
            for label, (text, color, icon) in zip(self.app.result_labels, original_results):
                self.app._set_result_label(label, text, color, icon=icon)
            self.app.update_idletasks()

    def test_copy_results_formats_discord_text_for_single_and_versus_modes(self):
        original_mode = self.app.team_mode_var.get()
        original_team_a = [entry.get() for entry in self.app.player_entries]
        original_team_b = self.app._get_team_b_names()
        original_balance = self.app.balance_strength_var.get()
        original_last_seed = self.app._last_used_seed
        original_roll_state = self.app._last_roll_state
        original_copy_state = self.app.copy_results_button.cget("state")
        original_results = [
            (label.cget("text"), label.cget("text_color"), label.cget("image"))
            for label in self.app.result_labels
        ]
        try:
            # 1 Team Discord copy
            self.app._set_team_mode("1 Team")
            for entry, name in zip(self.app.player_entries, ["Alpha", "Beta", "", ""]):
                self.app._set_entry_text(entry, name)
            self.randomize_with_seed(42)
            self.app.copy_results_button.invoke()
            self.app.update_idletasks()

            single_clip = self.app.clipboard_get()
            self.assertEqual(self.app.copy_results_button.cget("text"), "Copied!")
            self.assertIn("**Vermintide 2 - Randomized Careers** (Seed: `42`)", single_clip)
            self.assertIn(f"• **Alpha:** {self.app.result_labels[0].cget('text').replace(' - ', ' — ')}", single_clip)
            self.assertIn(f"• **Beta:** {self.app.result_labels[1].cget('text').replace(' - ', ' — ')}", single_clip)

            # 2 Teams (Versus) Discord copy
            self.app._set_team_mode("2 Teams (Versus)")
            self.app.balance_strength_var.set(True)
            for entry, name in zip(self.app.player_entries, ["A1", "A2", "A3", "A4"]):
                self.app._set_entry_text(entry, name)
            for entry, name in zip(self.app.team_b_player_entries, ["B1", "B2", "B3", "B4"]):
                self.app._set_entry_text(entry, name)
            self.randomize_with_seed(99)
            self.app.copy_results_button.invoke()
            self.app.update_idletasks()

            versus_clip = self.app.clipboard_get()
            self.assertIn("**Vermintide 2 - Versus Randomized Careers** (Seed: `99`)", versus_clip)
            self.assertIn("**Team A** (Power:", versus_clip)
            self.assertIn("**Team B** (Power:", versus_clip)
            self.assertIn("• **A1:**", versus_clip)
            self.assertIn("• **B4:**", versus_clip)
            self.assertIn("_Balanced teams enabled_", versus_clip)
        finally:
            if self.app._copy_feedback_after_id is not None:
                self.app.after_cancel(self.app._copy_feedback_after_id)
                self.app._copy_feedback_after_id = None
            self.app.copy_results_button.configure(text="Copy Results", state=original_copy_state)
            self.app._set_team_mode(original_mode)
            self.app._apply_preset("nicknames", original_team_a)
            self.app._team_b_names = original_team_b
            self.app._team_b_results = [None, None, None, None]
            self.app._strength_summary_text = None
            self.app.balance_strength_var.set(original_balance)
            self.app._last_roll_state = original_roll_state
            self.app._update_used_seed_display(original_last_seed)
            for label, (text, color, icon) in zip(self.app.result_labels, original_results):
                self.app._set_result_label(label, text, color, icon=icon)
            self.app.update_idletasks()

    def test_slot_lock_and_reroll_preserves_locked_slots_and_excludes_teammates(self):
        original_mode = self.app.team_mode_var.get()
        original_team_a = [entry.get() for entry in self.app.player_entries]
        original_last_seed = self.app._last_used_seed
        original_roll_state = self.app._last_roll_state
        original_copy_state = self.app.copy_results_button.cget("state")
        original_locked = list(self.app._team_a_names_locked)
        original_a_results = list(self.app._team_a_results)
        original_results = [
            (label.cget("text"), label.cget("text_color"), label.cget("image"))
            for label in self.app.result_labels
        ]
        try:
            self.app._set_team_mode("1 Team")
            for idx in range(4):
                self.app._team_a_names_locked[idx] = False
                self.app._team_a_results[idx] = None
                self.app._set_result_label(self.app.result_labels[idx], "—", "#8A8A9B")
                self.app._sync_slot_controls("team_a", idx)
                self.assertEqual(self.app.team_a_lock_buttons[idx].cget("state"), "disabled")
                self.assertEqual(self.app.team_a_reroll_buttons[idx].cget("state"), "normal")

            for entry, name in zip(self.app.player_entries, ["P1", "P2", "P3", "P4"]):
                self.app._set_entry_text(entry, name)
            self.randomize_with_seed(42)
            self.app.update_idletasks()

            for idx in range(4):
                self.assertEqual(self.app.team_a_lock_buttons[idx].cget("state"), "normal")

            for idx in range(3):
                self.app.team_a_lock_buttons[idx].invoke()
                self.assertTrue(self.app._team_a_names_locked[idx])
                self.assertEqual(self.app.team_a_lock_buttons[idx].cget("text"), "Locked")
                self.assertEqual(self.app.team_a_reroll_buttons[idx].cget("state"), "disabled")

            self.assertFalse(self.app._team_a_names_locked[3])
            self.assertEqual(self.app.team_a_lock_buttons[3].cget("text"), "Lock")
            self.assertEqual(self.app.team_a_reroll_buttons[3].cget("state"), "normal")

            locked_snapshot = list(self.app._team_a_results[:3])
            occupied_chars = {char for char, _cls in locked_snapshot}
            self.assertEqual(len(occupied_chars), 3)

            previous_slot3 = self.app._team_a_results[3]
            for _ in range(5):
                self.app.team_a_reroll_buttons[3].invoke()
                self.app.update_idletasks()
                self.assertEqual(self.app._team_a_results[:3], locked_snapshot)
                new_slot3 = self.app._team_a_results[3]
                self.assertNotIn(new_slot3[0], occupied_chars)
                self.assertNotEqual(new_slot3, previous_slot3)
                self.assertGreater(CHARACTERS[new_slot3[0]]["classes"][new_slot3[1]], 0)
                self.assertTrue(self.app.result_labels[3]._label.cget("image"))
                previous_slot3 = new_slot3

            self.assertIsNone(self.app._last_used_seed)
            self.assertEqual(self.app.used_seed_label.cget("text"), "Used seed: —")
            self.assertIn("(Custom reroll)", self.app.format_results_for_discord())

            # Full randomize preserves locked slots and excludes their characters
            self.app.randomize()
            self.app.update_idletasks()
            self.assertEqual(self.app._team_a_results[:3], locked_snapshot)
            self.assertNotIn(self.app._team_a_results[3][0], occupied_chars)

            # Unlocking re-enables per-slot reroll
            self.app.team_a_lock_buttons[0].invoke()
            self.assertFalse(self.app._team_a_names_locked[0])
            self.assertEqual(self.app.team_a_lock_buttons[0].cget("text"), "Lock")
            self.assertEqual(self.app.team_a_reroll_buttons[0].cget("state"), "normal")
        finally:
            self.app._set_team_mode(original_mode)
            self.app._apply_preset("nicknames", original_team_a)
            self.app._last_roll_state = original_roll_state
            self.app._update_used_seed_display(original_last_seed)
            self.app.copy_results_button.configure(state=original_copy_state)
            self.app._team_a_names_locked = original_locked
            self.app._team_a_results = original_a_results
            for idx, (label, (text, color, icon)) in enumerate(
                zip(self.app.result_labels, original_results)
            ):
                self.app._set_result_label(label, text, color, icon=icon)
                self.app._sync_slot_controls("team_a", idx)
            self.app.update_idletasks()

    def test_versus_mode_slot_lock_and_reroll_preserves_independent_teams(self):
        original_mode = self.app.team_mode_var.get()
        original_team_a = [entry.get() for entry in self.app.player_entries]
        original_team_b = self.app._get_team_b_names()
        original_balance = self.app.balance_strength_var.get()
        original_last_seed = self.app._last_used_seed
        original_roll_state = self.app._last_roll_state
        original_copy_state = self.app.copy_results_button.cget("state")
        original_a_locked = list(self.app._team_a_names_locked)
        original_a_results = list(self.app._team_a_results)
        original_results = [
            (label.cget("text"), label.cget("text_color"), label.cget("image"))
            for label in self.app.result_labels
        ]
        try:
            self.app._set_team_mode("2 Teams (Versus)")
            self.app.balance_strength_var.set(True)
            for entry, name in zip(self.app.player_entries, ["A1", "A2", "A3", "A4"]):
                self.app._set_entry_text(entry, name)
            for entry, name in zip(self.app.team_b_player_entries, ["B1", "B2", "B3", "B4"]):
                self.app._set_entry_text(entry, name)
            self.randomize_with_seed(42)
            self.app.update_idletasks()

            for idx in range(3):
                self.app.team_a_lock_buttons[idx].invoke()
            for idx in range(2):
                self.app.team_b_lock_buttons[idx].invoke()

            team_a_locked_snapshot = list(self.app._team_a_results[:3])
            team_b_locked_snapshot = list(self.app._team_b_results[:2])
            team_a_full_snapshot = list(self.app._team_a_results)
            team_b_other_chars = {
                self.app._team_b_results[idx][0] for idx in (0, 1, 3)
            }

            # Single-slot reroll on Team B slot 2 does not disturb Team A or other Team B slots
            self.app.team_b_reroll_buttons[2].invoke()
            self.app.update_idletasks()
            self.assertEqual(self.app._team_a_results, team_a_full_snapshot)
            self.assertEqual(self.app._team_b_results[:2], team_b_locked_snapshot)
            self.assertNotIn(self.app._team_b_results[2][0], team_b_other_chars)

            # Switching to 1 Team and back preserves Team B lock states and results
            rerolled_b = list(self.app._team_b_results)
            self.app._set_team_mode("1 Team")
            self.app._set_team_mode("2 Teams (Versus)")
            self.assertEqual(self.app._team_b_results, rerolled_b)
            self.assertEqual(self.app.team_b_lock_buttons[0].cget("text"), "Locked")
            self.assertEqual(self.app.team_b_reroll_buttons[0].cget("state"), "disabled")

            # Full Versus randomize preserves locked slots on both teams
            self.app.randomize()
            self.app.update_idletasks()
            self.assertEqual(self.app._team_a_results[:3], team_a_locked_snapshot)
            self.assertEqual(self.app._team_b_results[:2], team_b_locked_snapshot)
            self.assertEqual(len({char for char, _cls in self.app._team_a_results}), 4)
            self.assertEqual(len({char for char, _cls in self.app._team_b_results}), 4)
        finally:
            self.app._team_a_names_locked = original_a_locked
            self.app._team_a_results = original_a_results
            self.app._team_b_locked = [False, False, False, False]
            self.app._team_b_results = [None, None, None, None]
            self.app._set_team_mode(original_mode)
            self.app._apply_preset("nicknames", original_team_a)
            self.app._team_b_names = original_team_b
            self.app._strength_summary_text = None
            self.app.balance_strength_var.set(original_balance)
            self.app._last_roll_state = original_roll_state
            self.app._update_used_seed_display(original_last_seed)
            self.app.copy_results_button.configure(state=original_copy_state)
            for idx, (label, (text, color, icon)) in enumerate(
                zip(self.app.result_labels, original_results)
            ):
                self.app._set_result_label(label, text, color, icon=icon)
                self.app._sync_slot_controls("team_a", idx)
            self.app.update_idletasks()

    def test_zero_weights_are_excluded_and_global_random_is_untouched(self):
        with self.assertRaises(ValueError):
            weighted_choice({"A": 0, "B": 0})
        self.assertEqual(weighted_choice({"A": 0, "B": 5}), "B")

        custom_weights = {
            char: {"weight": data["weight"], "classes": dict(data["classes"])}
            for char, data in CHARACTERS.items()
        }
        custom_weights["Markus Kruber"]["weight"] = 0
        for cls_name in custom_weights["Bardin Goreksson"]["classes"]:
            custom_weights["Bardin Goreksson"]["classes"][cls_name] = 0

        pool = active_character_pool(custom_weights)
        self.assertEqual(
            set(pool),
            {"Kerillian", "Victor Saltzpyre", "Sienna Fuegonasus"},
        )

        random.seed(999)
        expected_global_next = random.random()
        random.seed(999)

        rolled = self.app.perform_randomization(
            ["P1", "P2", "P3"],
            seed=42,
            weights=custom_weights,
        )
        self.assertEqual(random.random(), expected_global_next)
        self.assertEqual(len(rolled), 3)
        self.assertEqual(
            {char for _, char, _ in rolled},
            {"Kerillian", "Victor Saltzpyre", "Sienna Fuegonasus"},
        )
        for _, _char, cls_name in rolled:
            self.assertNotEqual(cls_name, "None")

        with self.assertRaises(ValueError):
            self.app.perform_randomization(
                ["P1", "P2", "P3", "P4"],
                seed=42,
                weights=custom_weights,
            )

    def test_randomize_and_slot_reroll_warn_when_not_enough_active_characters(self):
        original_mode = self.app.team_mode_var.get()
        original_weights = self.app.get_current_weights()
        original_team_a = [entry.get() for entry in self.app.player_entries]
        original_team_b = self.app._get_team_b_names()
        original_last_seed = self.app._last_used_seed
        original_roll_state = self.app._last_roll_state
        original_copy_state = self.app.copy_results_button.cget("state")
        original_a_locked = list(self.app._team_a_names_locked)
        original_a_results = list(self.app._team_a_results)
        original_results = [
            (label.cget("text"), label.cget("text_color"), label.cget("image"))
            for label in self.app.result_labels
        ]
        try:
            self.app._set_team_mode("1 Team")
            for entry, name in zip(self.app.player_entries, ["P1", "P2", "P3", "P4"]):
                self.app._set_entry_text(entry, name)
            self.randomize_with_seed(42)
            self.app.update_idletasks()
            prior_results = list(self.app._team_a_results)
            prior_labels = [label.cget("text") for label in self.app.result_labels]

            # Disable 2 characters: 1 via character weight 0, 1 via all careers 0
            self.app.weight_controls["Markus Kruber"]["weight"].set_value(0)
            for cls_slider in self.app.weight_controls["Bardin Goreksson"]["classes"].values():
                cls_slider.set_value(0)

            with mock.patch("versus_randomizer_gui_new.messagebox.showwarning") as warn:
                self.app.randomize()
            warn.assert_called_once()
            self.assertIn("Not enough active characters", warn.call_args.args[0])
            self.assertEqual(self.app._team_a_results, prior_results)
            self.assertEqual([label.cget("text") for label in self.app.result_labels], prior_labels)

            # Reroll slot when teammates occupy all active characters warns and keeps prior slot
            for char in ("Kerillian", "Victor Saltzpyre", "Sienna Fuegonasus"):
                self.app.weight_controls[char]["weight"].set_value(100)
            # Re-roll with 4 active? Currently 3 active, disable 2 others so only 3 active total:
            # Make slot 3's teammates occupy 3 characters -> 0 active characters left for slot 3
            self.app._team_a_results = [
                ("Kerillian", "Shade"),
                ("Victor Saltzpyre", "Zealot"),
                ("Sienna Fuegonasus", "Battle Wizard"),
                ("Markus Kruber", "Mercenary"),
            ]
            with mock.patch("versus_randomizer_gui_new.messagebox.showwarning") as warn:
                self.app.team_a_reroll_buttons[3].invoke()
            warn.assert_called_once()
            self.assertIn("No active characters", warn.call_args.args[0])
            self.assertEqual(self.app._team_a_results[3], ("Markus Kruber", "Mercenary"))

            # Versus mode also checks Team B active character count
            self.app._set_team_mode("2 Teams (Versus)")
            for entry, name in zip(self.app.player_entries, ["A1", "", "", ""]):
                self.app._set_entry_text(entry, name)
            for entry, name in zip(self.app.team_b_player_entries, ["B1", "B2", "B3", "B4"]):
                self.app._set_entry_text(entry, name)
            with mock.patch("versus_randomizer_gui_new.messagebox.showwarning") as warn:
                self.app.randomize()
            warn.assert_called_once()
            self.assertIn("Team B", warn.call_args.args[1])
        finally:
            self.app._apply_preset("weights", original_weights)
            self.app._team_a_names_locked = original_a_locked
            self.app._team_a_results = original_a_results
            self.app._team_b_locked = [False, False, False, False]
            self.app._team_b_results = [None, None, None, None]
            self.app._set_team_mode(original_mode)
            self.app._apply_preset("nicknames", original_team_a)
            self.app._team_b_names = original_team_b
            self.app._strength_summary_text = None
            self.app._last_roll_state = original_roll_state
            self.app._update_used_seed_display(original_last_seed)
            self.app.copy_results_button.configure(state=original_copy_state)
            for idx, (label, (text, color, icon)) in enumerate(
                zip(self.app.result_labels, original_results)
            ):
                self.app._set_result_label(label, text, color, icon=icon)
                self.app._sync_slot_controls("team_a", idx)
            self.app.update_idletasks()


if __name__ == "__main__":
    unittest.main()
