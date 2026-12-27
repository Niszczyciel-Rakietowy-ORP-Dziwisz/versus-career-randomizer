import base64
import json
import math
import os
import random
import sys
import tempfile
import tkinter as tk
from copy import deepcopy
from pathlib import Path
from tkinter import messagebox, simpledialog

try:
    import customtkinter as ctk
except ImportError:
    raise ImportError("customtkinter is required. Install with: pip install customtkinter")


# Hardcoded Vermintide 2 characters and classes (same as CLI script)
CHARACTERS = {
    "Markus Kruber": {
        "weight": 100,
        "classes": {"Mercenary": 100, "Huntsman": 100, "Foot Knight": 0, "Grail Knight": 100}
    },
    "Bardin Goreksson": {
        "weight": 100,
        "classes": {"Ranger Veteran": 100, "Ironbreaker": 100, "Slayer": 100, "Outcast Engineer": 0}
    },
    "Kerillian": {
        "weight": 100,
        "classes": {"Waystalker": 100, "Handmaiden": 0, "Shade": 100, "Sister of the Thorn": 100}
    },
    "Victor Saltzpyre": {
        "weight": 100,
        "classes": {"Witch Hunter Captain": 100, "Bounty Hunter": 100, "Zealot": 100, "Warrior Priest": 0}
    },
    "Sienna Fuegonasus": {
        "weight": 100,
        "classes": {"Battle Wizard": 100, "Pyromancer": 100, "Unchained": 100, "Necromancer": 100}
    }
}

PRESET_CATEGORIES = ("nicknames", "weights", "strengths")
DEFAULT_PRESET_NAME = "Default"
EMPTY_PRESETS_LABEL = "No saved presets"
PRESET_STATUS_COLORS = {
    "Default": "#A8A8B8",
    "Saved": "#79C58F",
    "Modified": "#E3B341",
}

ICONS_DIR = Path(__file__).resolve().parent / "icons"
APP_ICON_PATH = ICONS_DIR / "Career_Randomizer.ico"
CHARACTER_ICON_FILES = {
    "Markus Kruber": "Kruber_icon",
    "Bardin Goreksson": "Bardin_icon",
    "Kerillian": "Kerillian_icon",
    "Victor Saltzpyre": "Saltzpyre_icon",
    "Sienna Fuegonasus": "Sienna_icon",
}
CAREER_ICON_FILES = {
    "Mercenary": "Kruber_mercenary_active",
    "Huntsman": "Kruber_huntsman_active",
    "Foot Knight": "Kruber_knight_active",
    "Grail Knight": "Kruber_gknight_active",
    "Ranger Veteran": "Dwarf_ranger_active",
    "Ironbreaker": "Dwarf_ironbreaker_active",
    "Slayer": "Dwarf_slayer_active",
    "Outcast Engineer": "Dwarf_outcast_active",
    "Waystalker": "Kerillian_waystalker_active",
    "Handmaiden": "Kerillian_handmaiden_active",
    "Shade": "Kerillian_shade_active",
    "Sister of the Thorn": "Kerillian_sister_of_the_torn_active",
    "Witch Hunter Captain": "Saltzpyre_wh_captain_active",
    "Bounty Hunter": "Victor_bounty_active",
    "Zealot": "Saltzpyre_zealot_active",
    "Warrior Priest": "Saltzpyre_warrior_priest_of_sigmar_active",
    "Battle Wizard": "Sienna_battlewizard_active",
    "Pyromancer": "Sienna_pyromancer_active",
    "Unchained": "Sienna_unchained_active",
    "Necromancer": "Sienna_necromancer_active",
}

TEAM_MODES = ("1 Team", "2 Teams (Versus)")
CAREER_STRENGTH_MIN = 1
CAREER_STRENGTH_MAX = 10
CAREER_STRENGTH = {
    "Mercenary": 7,
    "Huntsman": 8,
    "Foot Knight": 10,
    "Grail Knight": 3,
    "Ranger Veteran": 8,
    "Ironbreaker": 6,
    "Slayer": 4,
    "Outcast Engineer": 10,
    "Waystalker": 7,
    "Handmaiden": 7,
    "Shade": 4,
    "Sister of the Thorn": 5,
    "Witch Hunter Captain": 5,
    "Bounty Hunter": 7,
    "Zealot": 5,
    "Warrior Priest": 10,
    "Battle Wizard": 5,
    "Pyromancer": 7,
    "Unchained": 1,
    "Necromancer": 4,
}


def team_strength(assignments, strengths=None):
    """Return total career strength score for a list of (player, char, cls) assignments."""
    strength_map = CAREER_STRENGTH if strengths is None else strengths
    return sum(strength_map.get(cls, 1) for _, _, cls in assignments)


def default_preset_path():
    if os.name == "nt":
        configured_dir = os.environ.get("APPDATA")
        data_dir = (
            Path(configured_dir).expanduser()
            if configured_dir
            else Path.home() / "AppData" / "Roaming"
        )
    elif sys.platform == "darwin":
        data_dir = Path.home() / "Library" / "Application Support"
    else:
        configured_dir = os.environ.get("XDG_DATA_HOME")
        data_dir = (
            Path(configured_dir).expanduser()
            if configured_dir
            else Path.home() / ".local" / "share"
        )
    return data_dir / "Vermintide2CareerRandomizer" / "presets.json"


class PresetStore:
    """Persist independent nickname and weight presets in a user data file."""

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else default_preset_path()

    def list_names(self, category):
        self._validate_category(category)
        return sorted(self._read()[category])

    def get(self, category, name):
        self._validate_category(category)
        presets = self._read()[category]
        if name not in presets:
            raise KeyError(f"No {category} preset named '{name}' exists.")
        return presets[name]

    def save(self, category, name, value, overwrite=False):
        self._validate_category(category)
        self._validate_name(name)
        presets = self._read()
        category_presets = presets[category]
        if name in category_presets and not overwrite:
            return False
        category_presets[name] = value
        presets["last_selected"][category] = name
        self._write(presets)
        return True

    def rename(self, category, old_name, new_name, value, overwrite=False):
        self._validate_category(category)
        self._validate_name(new_name)
        presets = self._read()
        category_presets = presets[category]
        if old_name not in category_presets:
            raise KeyError(f"No {category} preset named '{old_name}' exists.")
        if new_name != old_name and new_name in category_presets and not overwrite:
            return False
        if new_name != old_name:
            del category_presets[old_name]
        category_presets[new_name] = value
        presets["last_selected"][category] = new_name
        self._write(presets)
        return True

    def delete(self, category, name):
        self._validate_category(category)
        presets = self._read()
        if name not in presets[category]:
            return False
        del presets[category][name]
        if presets["last_selected"][category] == name:
            presets["last_selected"][category] = None
        self._write(presets)
        return True

    def get_last_selected(self, category):
        self._validate_category(category)
        return self._read()["last_selected"][category]

    def mark_selected(self, category, name):
        self._validate_category(category)
        presets = self._read()
        if name is not None and name not in presets[category]:
            raise KeyError(f"No {category} preset named '{name}' exists.")
        presets["last_selected"][category] = name
        self._write(presets)

    @staticmethod
    def _validate_category(category):
        if category not in PRESET_CATEGORIES:
            raise ValueError(f"Unknown preset category: {category}")

    @staticmethod
    def _validate_name(name):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Configuration name cannot be empty.")
        if name == EMPTY_PRESETS_LABEL:
            raise ValueError(f"'{EMPTY_PRESETS_LABEL}' is reserved.")

    def _read(self):
        try:
            with self.path.open("r", encoding="utf-8") as preset_file:
                document = json.load(preset_file)
        except FileNotFoundError:
            return {
                **{category: {} for category in PRESET_CATEGORIES},
                "last_selected": {category: None for category in PRESET_CATEGORIES},
            }
        except json.JSONDecodeError as error:
            raise ValueError(f"Preset file contains invalid JSON: {self.path}") from error

        if not isinstance(document, dict):
            raise ValueError(f"Preset file must contain a JSON object: {self.path}")

        presets = {}
        for category in PRESET_CATEGORIES:
            category_presets = document.get(category, {})
            if not isinstance(category_presets, dict):
                raise ValueError(f"Preset category '{category}' must contain an object.")
            if not all(isinstance(name, str) for name in category_presets):
                raise ValueError(f"Preset names in '{category}' must be strings.")
            presets[category] = category_presets

        saved_selection = document.get("last_selected")
        if saved_selection is not None and not isinstance(saved_selection, dict):
            raise ValueError("The last-selected preset data must contain an object.")
        presets["last_selected"] = {}
        for category in PRESET_CATEGORIES:
            selected = (
                saved_selection.get(category)
                if saved_selection is not None
                else next(reversed(presets[category]), None)
            )
            if selected is not None and not isinstance(selected, str):
                raise ValueError(f"The last-selected preset for '{category}' must be a name.")
            if selected not in presets[category]:
                selected = None
            presets["last_selected"][category] = selected
        return presets

    def _write(self, document):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as preset_file:
                temporary_path = Path(preset_file.name)
                json.dump(document, preset_file, ensure_ascii=False, indent=2)
                preset_file.flush()
                os.fsync(preset_file.fileno())
            os.replace(temporary_path, self.path)
        except (OSError, TypeError):
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass
            raise


def weighted_choice(weight_dict, rng=None):
    """Selects a key from a dict based on positive weights."""
    rng = rng or random
    positive = [
        (choice, weight)
        for choice, weight in weight_dict.items()
        if weight > 0
    ]
    if not positive:
        raise ValueError("No choices with positive weight are available.")
    choices, weights = zip(*positive)
    return rng.choices(choices, weights=weights, k=1)[0]


def active_character_pool(weights=None, excluded_characters=None):
    """Return characters with weight > 0 and at least one career with weight > 0."""
    char_data = weights if weights else CHARACTERS
    excluded = set(excluded_characters or ())
    pool = {}
    for name, data in char_data.items():
        if name in excluded or data["weight"] <= 0:
            continue
        active_classes = {
            cls_name: cls_weight
            for cls_name, cls_weight in data["classes"].items()
            if cls_weight > 0
        }
        if active_classes:
            pool[name] = {
                "weight": data["weight"],
                "classes": active_classes,
            }
    return pool


def make_ui_font(size, weight="normal"):
    return ctk.CTkFont(family="Segoe UI", size=size, weight=weight)


class TkIconImage(ctk.CTkImage):
    """CTkImage backed by Tk PhotoImage so PNG icons scale with UI scale without PIL."""

    def __init__(self, master, path, size=(20, 20), gap=6):
        self._master = master
        self._light_image = None
        self._dark_image = None
        self._source = tk.PhotoImage(master=master, file=str(path))
        self._size = size
        self._gap = gap
        self._configure_callback_list = []
        self._scaled_photo_images = {}

    def _get_scaled_size(self, widget_scaling):
        return (
            max(1, round(self._size[0] * widget_scaling)),
            max(1, round(self._size[1] * widget_scaling)),
        )

    def create_scaled_photo_image(self, widget_scaling, appearance_mode):
        scaled_width, scaled_height = self._get_scaled_size(widget_scaling)
        scaled_gap = max(0, round(self._gap * widget_scaling))
        cache_key = (scaled_width, scaled_height, scaled_gap)
        cached = self._scaled_photo_images.get(cache_key)
        if cached is not None:
            return cached

        src_width = self._source.width()
        src_height = self._source.height()
        ratio = min(scaled_width / src_width, scaled_height / src_height)
        target_width = max(1, round(src_width * ratio))
        target_height = max(1, round(src_height * ratio))

        gcd_width = math.gcd(target_width, src_width)
        gcd_height = math.gcd(target_height, src_height)
        zoomed = self._source.zoom(target_width // gcd_width, target_height // gcd_height)
        resized = zoomed.subsample(src_width // gcd_width, src_height // gcd_height)

        padded = tk.PhotoImage(
            master=self._master,
            width=scaled_width + scaled_gap,
            height=scaled_height,
        )
        dest_x = max(0, (scaled_width - resized.width()) // 2)
        dest_y = max(0, (scaled_height - resized.height()) // 2)
        padded.tk.call(padded, "copy", resized, "-to", dest_x, dest_y)

        self._scaled_photo_images[cache_key] = padded
        return padded


class NonScrollableSlider(ctk.CTkSlider):
    """Forward mouse-wheel events to the containing scrollable frame."""

    def _mouse_scroll_event(self, event):
        scrollable_frame = self.master
        while (
            scrollable_frame is not None
            and not isinstance(scrollable_frame, ctk.CTkScrollableFrame)
        ):
            scrollable_frame = scrollable_frame.master

        if scrollable_frame is not None:
            canvas = scrollable_frame._parent_canvas
            if sys.platform.startswith("win"):
                scroll_units = -int(event.delta / 6)
            elif sys.platform == "darwin":
                scroll_units = -event.delta
            else:
                scroll_units = -1 if event.num == 4 else 1

            if scrollable_frame._shift_pressed:
                if canvas.xview() != (0.0, 1.0):
                    canvas.xview("scroll", scroll_units, "units")
            elif canvas.yview() != (0.0, 1.0):
                canvas.yview("scroll", scroll_units, "units")

        return "break"


class StyledSlider(ctk.CTkFrame):
    """A prettier slider with editable value display and gradient styling."""

    def __init__(self, master, variable, from_=0, to=100, width=250,
                 progress_color="#FFD700", button_color="#FFA500",
                 track_color="#3a3a4e", label_text="", label_image=None,
                 label_width=216, font_size=13, number_of_steps=None, **kwargs):
        super().__init__(master, fg_color="transparent")

        self.variable = variable
        self.from_ = from_
        self.to = to
        self.progress_color = progress_color
        self.button_color = button_color

        # Label on the left
        if label_text:
            self.label = ctk.CTkLabel(
                self, text=label_text, width=label_width, anchor="w",
                image=label_image, compound="left",
                font=make_ui_font(font_size), fg_color="transparent"
            )
            self.label.pack(side="left", padx=(0, 8))

        # Editable value entry on the right
        self.value_entry = ctk.CTkEntry(
            self, width=45, justify="center",
            font=make_ui_font(max(10, font_size - 1), "bold"), fg_color="#3a3a4e",
            border_color="#FFD700", border_width=1, text_color="#FFD700"
        )
        self.value_entry.pack(side="right", padx=(5, 0))
        self.value_entry.insert(0, str(variable.get()))

        # Bind events for manual editing
        self.value_entry.bind("<Return>", self._on_entry_submit)
        self.value_entry.bind("<FocusOut>", self._on_entry_focus_out)

        # The actual slider in the middle
        self.slider = NonScrollableSlider(
            self, from_=from_, to=to, variable=variable, width=width - 230,
            progress_color=progress_color, button_color=button_color,
            fg_color=track_color, height=8, button_corner_radius=10,
            number_of_steps=number_of_steps,
            command=self._on_change
        )
        self.slider.pack(side="left", fill="x", expand=True)

    def _on_change(self, value):
        """Update the entry when slider changes."""
        int_val = int(round(value))
        current_text = self.value_entry.get()
        if str(int_val) != current_text:
            self.value_entry.delete(0, tk.END)
            self.value_entry.insert(0, str(int_val))

    def _on_entry_submit(self, event):
        """Handle Enter key in the entry field."""
        self._apply_entry_value()

    def _on_entry_focus_out(self, event):
        """Handle focus loss - apply value when user clicks away."""
        self._apply_entry_value()

    def _apply_entry_value(self):
        """Parse and apply the value typed in the entry field."""
        try:
            val = int(self.value_entry.get())
            # Clamp to range
            val = max(self.from_, min(self.to, val))
            self.variable.set(val)
            # Update display to clamped value
            self.value_entry.delete(0, tk.END)
            self.value_entry.insert(0, str(val))
        except ValueError:
            # Invalid input - reset to current variable value
            self.value_entry.delete(0, tk.END)
            self.value_entry.insert(0, str(self.variable.get()))

    def get(self):
        return self.variable.get()

    def set_value(self, value):
        self.variable.set(value)
        self._on_change(value)


class VersusRandomizerApp(ctk.CTk):
    """Modern customtkinter GUI for the Vermintide 2 career randomizer."""

    def __init__(self, preset_store=None):
        super().__init__()
        self.title("Vermintide 2 - Career Randomizer")
        self._application_icon_image = None
        self._set_application_icon()
        self.geometry("860x550")
        self.minsize(820, 520)

        screen_resolution = (self.winfo_screenwidth(), self.winfo_screenheight())
        screen_long_side = max(screen_resolution)
        initial_scale = 2.0 if screen_long_side >= 3000 else 1.25 if screen_long_side >= 2000 else 1.0
        self.ui_scale = tk.DoubleVar(value=initial_scale)
        self._custom_ui_scale = ctk.ScalingTracker.widget_scaling
        self.apply_ui_scale()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.player_entries = []
        self.team_a_lock_buttons = []
        self.team_a_reroll_buttons = []
        self.team_b_player_entries = []
        self.team_b_result_labels = []
        self.team_b_lock_buttons = []
        self.team_b_reroll_buttons = []
        self.team_mode_var = tk.StringVar(value="1 Team")
        self.balance_strength_var = tk.BooleanVar(value=True)
        self._team_a_names_locked = [False, False, False, False]
        self._team_a_results = [None, None, None, None]
        self._team_b_names = ["", "", "", ""]
        self._team_b_locked = [False, False, False, False]
        self._team_b_results = [None, None, None, None]
        self._team_b_frame = None
        self._balance_checkbox = None
        self._strength_menu_button = None
        self._strength_summary_label = None
        self._strength_summary_text = None
        self._team_scrollbar_visible = False
        self._last_used_seed = None
        self._last_roll_state = None
        self._copy_feedback_after_id = None

        # Weight entry references: {char_name: {"weight": entry, "classes": {class_name: entry}}}
        self.weight_entries = {}
        self.weight_controls = {}
        self.strength_entries = {}
        self.strength_controls = {}
        self.preset_store = preset_store if preset_store is not None else PresetStore()
        self.preset_controls = {}
        self._preset_status_baselines = {}
        self._preset_status_baseline_states = {}
        self._preset_status_update_in_progress = False
        self.credits_dialog = None
        self._icon_cache = {}

        self.setup_ui()
        for category in PRESET_CATEGORIES:
            self._set_preset_status_baseline(
                category,
                "Default",
                self._default_preset_value(category),
            )
        self._restore_saved_presets()

    @staticmethod
    def _read_png_from_ico(icon_path):
        icon_data = icon_path.read_bytes()
        if icon_data[:4] != b"\x00\x00\x01\x00":
            raise ValueError(f"Invalid ICO file: {icon_path}")

        entry_count = int.from_bytes(icon_data[4:6], "little")
        png_signature = b"\x89PNG\r\n\x1a\n"
        for index in range(entry_count):
            entry_offset = 6 + index * 16
            image_size = int.from_bytes(
                icon_data[entry_offset + 8:entry_offset + 12],
                "little",
            )
            image_offset = int.from_bytes(
                icon_data[entry_offset + 12:entry_offset + 16],
                "little",
            )
            image_data = icon_data[image_offset:image_offset + image_size]
            if image_data.startswith(png_signature):
                return base64.b64encode(image_data).decode("ascii")

        raise ValueError(f"No PNG image data found in ICO file: {icon_path}")

    def _set_application_icon(self):
        if sys.platform == "win32":
            self.iconbitmap(default=str(APP_ICON_PATH))
            return

        self._application_icon_image = tk.PhotoImage(
            master=self,
            data=self._read_png_from_ico(APP_ICON_PATH),
        )
        self.iconphoto(True, self._application_icon_image)

    def apply_ui_scale(self):
        """Apply one overall scale to widgets, text, and window dimensions."""
        current_widget_scale = ctk.ScalingTracker.get_widget_scaling(self)
        display_dpi_scale = current_widget_scale / self._custom_ui_scale
        custom_scale = max(0.4, self.ui_scale.get() / display_dpi_scale)
        ctk.set_widget_scaling(custom_scale)
        ctk.set_window_scaling(custom_scale)
        self._custom_ui_scale = custom_scale
        if hasattr(self, "preset_controls"):
            self._update_weight_preset_alignment()

    def setup_ui(self):
        """Set up the main UI layout with tabs."""
        # Title bar with UI scale dropdown in top-right corner
        title_frame = ctk.CTkFrame(self)
        title_frame.pack(fill="x", padx=14, pady=(10, 4))

        title_frame.grid_columnconfigure(0, weight=1, uniform="title_sides")
        title_frame.grid_columnconfigure(1, weight=0)
        title_frame.grid_columnconfigure(2, weight=1, uniform="title_sides")

        self.credits_button = ctk.CTkButton(
            title_frame,
            text="Credits",
            width=68,
            height=28,
            font=make_ui_font(11),
            fg_color="transparent",
            hover_color="#35354d",
            border_width=1,
            border_color="#464657",
            text_color="#B8B8C8",
            command=self._show_credits_dialog,
        )
        self.credits_button.grid(row=0, column=0, sticky="w", padx=5)

        ctk.CTkLabel(
            title_frame,
            text="Vermintide 2 - Career Randomizer",
            font=make_ui_font(24, "bold"),
            text_color="#FFD700"
        ).grid(row=0, column=1)

        scale_frame = ctk.CTkFrame(title_frame, fg_color="transparent")
        scale_frame.grid(row=0, column=2, sticky="e", padx=5)

        ctk.CTkLabel(
            scale_frame,
            text="UI Scale:",
            font=make_ui_font(12),
            anchor="e"
        ).pack(side="left", padx=(0, 5))

        scale_options = ["100%", "125%", "150%", "200%"]
        scale_values = [1.0, 1.25, 1.5, 2.0]
        
        initial_scale_label = f"{round(self.ui_scale.get() * 100)}%"
        self.scale_display_var = tk.StringVar(value=initial_scale_label)
        
        def on_scale_change(selected_value):
            idx = scale_options.index(selected_value)
            self.ui_scale.set(scale_values[idx])
            self.apply_ui_scale()

        scale_dropdown = ctk.CTkOptionMenu(
            scale_frame,
            variable=self.scale_display_var,
            values=scale_options,
            font=make_ui_font(12),
            width=80,
            command=lambda x: on_scale_change(x)
        )
        scale_dropdown.pack(side="left")

        # Tab view
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill="both", expand=True, padx=12, pady=(8, 10))

        team_tab = self.tabview.add("Team Setup")
        weights_tab = self.tabview.add("Character Weights")
        strength_tab = self.tabview.add("Career Strength")

        self.setup_team_tab(team_tab)
        self.setup_weights_tab(weights_tab)
        self.setup_strength_tab(strength_tab)

    def _show_credits_dialog(self):
        if self.credits_dialog is not None and self.credits_dialog.winfo_exists():
            self.credits_dialog.lift()
            self.credits_dialog.focus_force()
            return self.credits_dialog

        dialog = ctk.CTkToplevel(self)
        self.credits_dialog = dialog
        dialog.title("Credits")
        dialog.transient(self)
        dialog.resizable(False, False)

        content = ctk.CTkFrame(dialog, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=12, pady=12)

        card = ctk.CTkFrame(content, fg_color="#2a2a3e", corner_radius=12)
        card.pack(expand=True, padx=12, pady=12)

        ctk.CTkLabel(
            card,
            text="Special thanks",
            font=make_ui_font(24, "bold"),
            text_color="#FFD700",
        ).pack(padx=32, pady=(28, 12))

        credits_text = ctk.CTkTextbox(
            card,
            width=640,
            height=160,
            corner_radius=0,
            border_width=0,
            fg_color="transparent",
            text_color="#D9D9E5",
            font=make_ui_font(14),
            wrap="word",
            activate_scrollbars=False,
        )
        credits_text.pack(padx=22, pady=(0, 16))

        credits_runs = (
            ("· To ", None),
                ("Xasthur", "highlight"),
            (" for mobilizing me to move my lazy ass and make this project happen\n", None),
            ("· To ", None),
                ("Carind", "highlight"),
            (" for making the original career randomizer\n", None),
            ("· To ", None),
                ("Carind", "highlight"),
            (" (again), ", None),
                ("Lucas", "highlight"),
            (" and ", None),
                ("Jerkhan", "highlight"),
            (" for making FaLLeN's versus life miserable\n", None),
            ("· To ", None),
                ("Unknown (Hank)", "highlight"),
            (" and all trolls in Taal's Horn Basement discord for unity in trolling\n", None),
            ("· To ", None),
                            ("AkGSkul", "highlight"),
            (" for making versus guides in brave attempt to make us good players (spoiler alert: mission failed, we still succ)\n", None),
            ("· To ", None),
                ("Vror", "highlight"),
            (" for giving me an opportunity to place you on this list to just say FUCK YOU (XD)\n", None),
            ("· And finally to ", None),
                ("FaLLeN", "highlight"),
            (", for making ", None),
            ("a lot of bastards", "strikethrough"),
            (" versus 10x funnier\n", None),
        )
        for text, tag in credits_runs:
            start = credits_text.index("end-1c")
            credits_text.insert(start, text)
            if tag is not None:
                end = credits_text.index("end-1c")
                credits_text.tag_add(tag, start, end)

        credits_text.tag_config(
            "highlight",
            foreground="#FFD700",
            underline=True,
        )
        credits_text.tag_config(
            "strikethrough",
            foreground="#9292A3",
            overstrike=True,
        )
        credits_text.configure(state="disabled")
        stop_gallery_animation = self._create_credits_gallery(card, dialog)

        # ctk.CTkLabel(
        #     card,
        #     text="Built with Python and CustomTkinter.",
        #     font=make_ui_font(13),
        #     text_color="#B8B8C8",
        # ).pack(padx=32, pady=(0, 12))

        ctk.CTkLabel(
            card,
            text=(
                "Remember, it's a joke, not a dick - don't take it so hard\n"
                "But if you feel offended - good. You should be XD\n"
                "This is an official fan-made piece of garbage, but it works (kinda).\n"
                "ENJOY"
            ),
            font=make_ui_font(11),
            text_color="#9292A3",
            wraplength=460,
            justify="center",
        ).pack(padx=32, pady=(0, 28))

        def close_dialog():
            stop_gallery_animation()
            if self.credits_dialog is dialog:
                self.credits_dialog = None
            dialog.destroy()

        dialog.protocol("WM_DELETE_WINDOW", close_dialog)
        ctk.CTkButton(
            card,
            text="Close",
            width=90,
            command=close_dialog,
        ).pack(pady=(0, 20))

        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - dialog.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - dialog.winfo_height()) // 2
        x = max(0, min(x, self.winfo_screenwidth() - dialog.winfo_width()))
        y = max(0, min(y, self.winfo_screenheight() - dialog.winfo_height()))
        dialog.geometry(f"+{x}+{y}")
        dialog.focus_force()
        return dialog

    def _create_credits_gallery(self, parent, dialog):
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        canvas_width = round(640 * scale)
        canvas_height = round(300 * scale)
        max_image_width = round(450 * scale)
        max_image_height = round(240 * scale)
        image_gap = round(18 * scale)

        ctk.CTkLabel(
            parent,
            text="FaLLeN's Gallery",
            font=make_ui_font(12, "bold"),
            text_color="#B8B8C8",
        ).pack(padx=22, pady=(0, 4))

        gallery_path = Path(__file__).resolve().parent / "fallens_gallery"
        image_paths = sorted(
            gallery_path.glob("*.png"),
            key=lambda path: path.name.casefold(),
        )
        if not image_paths:
            ctk.CTkLabel(
                parent,
                text="No PNG images found in fallens_gallery.",
                font=make_ui_font(11),
                text_color="#9292A3",
            ).pack(padx=22, pady=(0, 12))
            return lambda: None

        photos = []
        load_errors = []
        for image_path in image_paths:
            source = None
            try:
                source = tk.PhotoImage(master=dialog, file=str(image_path))
                reduction = max(
                    1,
                    (source.width() + max_image_width - 1) // max_image_width,
                    (source.height() + max_image_height - 1) // max_image_height,
                )
                thumbnail = source.subsample(reduction, reduction)
            except tk.TclError as error:
                load_errors.append(f"{image_path.name}: {error}")
            else:
                photos.append((thumbnail, image_path))
            finally:
                source = None

        if load_errors:
            error_text = f"Could not load gallery image: {load_errors[0]}"
            if len(load_errors) > 1:
                error_text += f" (and {len(load_errors) - 1} more)"
            ctk.CTkLabel(
                parent,
                text=error_text,
                font=make_ui_font(10),
                text_color="#D78E8E",
                wraplength=500,
            ).pack(padx=22, pady=(0, 8))

        if not photos:
            ctk.CTkLabel(
                parent,
                text="No readable PNG images found in fallens_gallery.",
                font=make_ui_font(11),
                text_color="#9292A3",
            ).pack(padx=22, pady=(0, 12))
            return lambda: None

        start_index = random.SystemRandom().randrange(len(photos))
        photos = photos[start_index:] + photos[:start_index]

        gallery_frame = ctk.CTkFrame(
            parent,
            fg_color="transparent",
            width=640,
            height=300,
        )
        gallery_frame.pack(padx=22, pady=(0, 12))
        canvas = tk.Canvas(
            gallery_frame,
            width=canvas_width,
            height=canvas_height,
            background="#2a2a3e",
            borderwidth=0,
            highlightthickness=0,
        )
        canvas.pack(fill="both", expand=True)

        center_y = canvas_height / 2
        image_items = []
        x = 4 * scale
        for photo, image_path in photos:
            image_item = canvas.create_image(
                x,
                center_y,
                image=photo,
                anchor="w",
                tags=("gallery_image",),
            )
            image_items.append((image_item, photo))
            canvas.tag_bind(
                image_item,
                "<Button-1>",
                lambda _event, path=image_path: self._open_gallery_image(path),
            )
            canvas.tag_bind(
                image_item,
                "<Enter>",
                lambda _event: canvas.configure(cursor="hand2"),
            )
            canvas.tag_bind(
                image_item,
                "<Leave>",
                lambda _event: canvas.configure(cursor=""),
            )
            x += photo.width() + image_gap

        animation_id = None
        scroll_step = 0.6 * scale

        def recycle_offscreen_images():
            right_edge = max(
                canvas.coords(image_item)[0] + photo.width()
                for image_item, photo in image_items
            )
            for image_item, photo in sorted(
                image_items,
                key=lambda item: canvas.coords(item[0])[0],
            ):
                image_x, _ = canvas.coords(image_item)
                if image_x + photo.width() < 0:
                    canvas.coords(image_item, right_edge + image_gap, center_y)
                    right_edge += photo.width() + image_gap

        def ordered_gallery_items():
            return sorted(
                image_items,
                key=lambda item: canvas.coords(item[0])[0],
            )

        def show_next_image():
            recycle_offscreen_images()
            first_item, first_photo = ordered_gallery_items()[0]
            canvas.move(
                "gallery_image",
                -(first_photo.width() + image_gap),
                0,
            )
            recycle_offscreen_images()

        def show_previous_image():
            recycle_offscreen_images()
            ordered_items = ordered_gallery_items()
            left_edge = canvas.coords(ordered_items[0][0])[0]
            last_item, last_photo = ordered_items[-1]
            canvas.move(
                "gallery_image",
                last_photo.width() + image_gap,
                0,
            )
            canvas.coords(last_item, left_edge, center_y)

        previous_button = ctk.CTkButton(
            gallery_frame,
            text="‹",
            width=38,
            height=48,
            font=make_ui_font(24, "bold"),
            fg_color="#36364D",
            hover_color="#50506A",
            command=show_previous_image,
        )
        previous_button.place(relx=0, rely=0.5, x=8, anchor="w")
        next_button = ctk.CTkButton(
            gallery_frame,
            text="›",
            width=38,
            height=48,
            font=make_ui_font(24, "bold"),
            fg_color="#36364D",
            hover_color="#50506A",
            command=show_next_image,
        )
        next_button.place(relx=1, rely=0.5, x=-8, anchor="e")

        def animate_gallery():
            nonlocal animation_id
            if not dialog.winfo_exists():
                animation_id = None
                return

            canvas.move("gallery_image", -scroll_step, 0)
            recycle_offscreen_images()

            animation_id = dialog.after(40, animate_gallery)

        def stop_animation():
            nonlocal animation_id
            if animation_id is not None:
                dialog.after_cancel(animation_id)
                animation_id = None

        animation_id = dialog.after(40, animate_gallery)
        return stop_animation

    def _open_gallery_image(self, image_path):
        image_path = Path(image_path)
        parent = self.credits_dialog
        if parent is None or not parent.winfo_exists():
            parent = self

        try:
            image = tk.PhotoImage(master=self, file=str(image_path))
        except tk.TclError as error:
            messagebox.showerror(
                "Unable to open image",
                f"Could not open '{image_path.name}':\n{error}",
                parent=parent,
            )
            return None

        scale = ctk.ScalingTracker.get_widget_scaling(self)
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        view_width = min(image.width(), max(1, screen_width - round(80 * scale)))
        view_height = min(image.height(), max(1, screen_height - round(120 * scale)))

        viewer = ctk.CTkToplevel(parent)
        viewer.title(image_path.name)
        viewer.transient(parent)
        viewer.resizable(True, True)

        content = ctk.CTkFrame(viewer, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=10, pady=10)
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(0, weight=1)

        image_canvas = tk.Canvas(
            content,
            width=view_width,
            height=view_height,
            background="#1b1b27",
            borderwidth=0,
            highlightthickness=0,
        )
        image_canvas.grid(row=0, column=0, sticky="nsew")
        image_item = image_canvas.create_image(
            0,
            0,
            image=image,
            anchor="nw",
            tags=("full_resolution_image",),
        )
        image_canvas.image = image
        image_canvas.configure(
            scrollregion=(0, 0, image.width(), image.height()),
        )

        vertical_scrollbar = ctk.CTkScrollbar(
            content,
            orientation="vertical",
            command=image_canvas.yview,
        )
        horizontal_scrollbar = ctk.CTkScrollbar(
            content,
            orientation="horizontal",
            command=image_canvas.xview,
        )
        vertical_visible = image.height() > view_height
        horizontal_visible = image.width() > view_width
        if vertical_visible:
            vertical_scrollbar.grid(row=0, column=1, sticky="ns")
        if horizontal_visible:
            horizontal_scrollbar.grid(row=1, column=0, sticky="ew")
        image_canvas.configure(
            xscrollcommand=horizontal_scrollbar.set,
            yscrollcommand=vertical_scrollbar.set,
        )

        zoom_levels = ((1, 4), (1, 2), (3, 4), (1, 1), (3, 2), (2, 1))
        zoom_index = zoom_levels.index((1, 1))
        current_image = image
        pan_active = False

        zoom_controls = ctk.CTkFrame(content, fg_color="transparent")
        zoom_controls.grid(row=2, column=0, columnspan=2, pady=(8, 0))

        def refresh_viewport(x_position=0, y_position=0):
            nonlocal horizontal_visible, vertical_visible
            canvas_width = image_canvas.winfo_width()
            canvas_height = image_canvas.winfo_height()
            if canvas_width <= 1 or canvas_height <= 1:
                return

            vertical_width = vertical_scrollbar.winfo_reqwidth()
            horizontal_height = horizontal_scrollbar.winfo_reqheight()
            base_width = canvas_width + (
                vertical_width if vertical_visible else 0
            )
            base_height = canvas_height + (
                horizontal_height if horizontal_visible else 0
            )
            show_horizontal = current_image.width() > base_width
            show_vertical = current_image.height() > base_height
            for _ in range(3):
                next_horizontal = current_image.width() > (
                    base_width - (vertical_width if show_vertical else 0)
                )
                next_vertical = current_image.height() > (
                    base_height - (horizontal_height if show_horizontal else 0)
                )
                if (next_horizontal, next_vertical) == (
                    show_horizontal,
                    show_vertical,
                ):
                    break
                show_horizontal = next_horizontal
                show_vertical = next_vertical

            layout_changed = (
                show_horizontal != horizontal_visible
                or show_vertical != vertical_visible
            )
            if show_vertical != vertical_visible:
                vertical_visible = show_vertical
                if vertical_visible:
                    vertical_scrollbar.grid(row=0, column=1, sticky="ns")
                else:
                    vertical_scrollbar.grid_remove()
            if show_horizontal != horizontal_visible:
                horizontal_visible = show_horizontal
                if horizontal_visible:
                    horizontal_scrollbar.grid(row=1, column=0, sticky="ew")
                else:
                    horizontal_scrollbar.grid_remove()
            if layout_changed:
                return

            canvas_width = image_canvas.winfo_width()
            canvas_height = image_canvas.winfo_height()
            image_canvas.coords(
                image_item,
                max(0, (canvas_width - current_image.width()) / 2),
                max(0, (canvas_height - current_image.height()) / 2),
            )
            image_canvas.configure(
                scrollregion=(
                    0,
                    0,
                    max(canvas_width, current_image.width()),
                    max(canvas_height, current_image.height()),
                ),
            )
            if current_image.width() > canvas_width:
                image_canvas.xview_moveto(x_position)
            else:
                image_canvas.xview_moveto(0)
            if current_image.height() > canvas_height:
                image_canvas.yview_moveto(y_position)
            else:
                image_canvas.yview_moveto(0)

        def set_zoom(new_index):
            nonlocal current_image, zoom_index
            new_index = max(0, min(new_index, len(zoom_levels) - 1))
            if new_index == zoom_index:
                return

            x_position = image_canvas.xview()[0]
            y_position = image_canvas.yview()[0]
            zoom_index = new_index
            numerator, denominator = zoom_levels[zoom_index]
            if numerator == denominator:
                current_image = image
            elif numerator == 1:
                current_image = image.subsample(denominator, denominator)
            else:
                current_image = image.zoom(numerator, numerator).subsample(
                    denominator,
                    denominator,
                )
            image_canvas.itemconfigure(image_item, image=current_image)
            image_canvas.image = current_image
            image_canvas.configure(
                scrollregion=(0, 0, current_image.width(), current_image.height()),
            )
            zoom_status_button.configure(
                text=f"{round(numerator * 100 / denominator)}%",
            )
            zoom_out_button.configure(
                state="normal" if zoom_index > 0 else "disabled",
            )
            zoom_in_button.configure(
                state="normal" if zoom_index < len(zoom_levels) - 1 else "disabled",
            )
            refresh_viewport(x_position, y_position)

        def zoom_with_wheel(event):
            if event.delta:
                set_zoom(zoom_index + (1 if event.delta > 0 else -1))
            return "break"

        def zoom_with_x11_wheel(event):
            set_zoom(zoom_index + (1 if event.num == 4 else -1))
            return "break"

        def reset_zoom():
            set_zoom(zoom_levels.index((1, 1)))

        def start_pan(event):
            nonlocal pan_active
            pan_active = (
                current_image.width() > image_canvas.winfo_width()
                or current_image.height() > image_canvas.winfo_height()
            )
            if pan_active:
                image_canvas.scan_mark(event.x, event.y)
                image_canvas.configure(cursor="fleur")
            else:
                image_canvas.configure(cursor="")
            return "break"

        def pan_image(event):
            if pan_active:
                image_canvas.scan_dragto(event.x, event.y, gain=1)
            return "break"

        def stop_pan(_event=None):
            nonlocal pan_active
            pan_active = False
            image_canvas.configure(cursor="")
            return "break"

        zoom_out_button = ctk.CTkButton(
            zoom_controls,
            text="-",
            width=38,
            command=lambda: set_zoom(zoom_index - 1),
        )
        zoom_out_button.pack(side="left", padx=(0, 6))
        zoom_status_button = ctk.CTkButton(
            zoom_controls,
            text="100%",
            width=64,
            command=reset_zoom,
        )
        zoom_status_button.pack(side="left", padx=6)
        zoom_in_button = ctk.CTkButton(
            zoom_controls,
            text="+",
            width=38,
            command=lambda: set_zoom(zoom_index + 1),
        )
        zoom_in_button.pack(side="left", padx=(6, 0))
        ctk.CTkLabel(
            zoom_controls,
            text="+/-/0 • Esc",
            font=make_ui_font(10),
            text_color="#9292A3",
        ).pack(side="left", padx=(6, 0))

        refresh_pending = False

        def schedule_viewport_refresh(_event=None):
            nonlocal refresh_pending
            if not refresh_pending:
                refresh_pending = True
                viewer.after_idle(run_scheduled_viewport_refresh)

        def run_scheduled_viewport_refresh():
            nonlocal refresh_pending
            refresh_pending = False
            if viewer.winfo_exists():
                refresh_viewport(
                    image_canvas.xview()[0],
                    image_canvas.yview()[0],
                )

        def close_viewer(_event=None):
            if viewer.winfo_exists():
                viewer.destroy()
            return "break"

        def zoom_in_shortcut(_event=None):
            set_zoom(zoom_index + 1)
            return "break"

        def zoom_out_shortcut(_event=None):
            set_zoom(zoom_index - 1)
            return "break"

        def reset_zoom_shortcut(_event=None):
            reset_zoom()
            return "break"

        image_canvas.bind("<Configure>", schedule_viewport_refresh)
        image_canvas.bind("<ButtonPress-1>", start_pan)
        image_canvas.bind("<B1-Motion>", pan_image)
        image_canvas.bind("<ButtonRelease-1>", stop_pan)
        image_canvas.bind("<MouseWheel>", zoom_with_wheel)
        image_canvas.bind("<Button-4>", zoom_with_x11_wheel)
        image_canvas.bind("<Button-5>", zoom_with_x11_wheel)
        viewer.bind("<Escape>", close_viewer)
        viewer.bind("<KeyPress-plus>", zoom_in_shortcut)
        viewer.bind("<KeyPress-equal>", zoom_in_shortcut)
        viewer.bind("<KP_Add>", zoom_in_shortcut)
        viewer.bind("<KeyPress-minus>", zoom_out_shortcut)
        viewer.bind("<KP_Subtract>", zoom_out_shortcut)
        viewer.bind("<KeyPress-0>", reset_zoom_shortcut)
        viewer.bind("<KP_0>", reset_zoom_shortcut)

        viewer.update_idletasks()
        window_width = min(viewer.winfo_reqwidth(), screen_width)
        window_height = min(viewer.winfo_reqheight(), screen_height)
        window_scale = ctk.ScalingTracker.get_window_scaling(viewer)
        geometry_width = max(1, math.ceil(window_width / window_scale))
        geometry_height = max(1, math.ceil(window_height / window_scale))
        if round(geometry_width * window_scale) > screen_width:
            geometry_width = max(1, round(window_width / window_scale))
        if round(geometry_height * window_scale) > screen_height:
            geometry_height = max(1, round(window_height / window_scale))
        viewer.geometry(f"{geometry_width}x{geometry_height}")
        viewer.update_idletasks()

        x = parent.winfo_rootx() + (parent.winfo_width() - window_width) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - window_height) // 2
        x = max(0, min(x, screen_width - window_width))
        y = max(0, min(y, screen_height - window_height))
        viewer.geometry(f"+{x}+{y}")
        viewer.update_idletasks()
        refresh_viewport()
        viewer.focus_force()
        return viewer

    def _setup_preset_controls(self, parent, category, scrollbar_width=None):
        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.pack(fill="x", padx=8, pady=(4, 2))

        if category == "nicknames":
            self.team_mode_switch = ctk.CTkSegmentedButton(
                toolbar,
                values=list(TEAM_MODES),
                variable=self.team_mode_var,
                command=self._on_team_mode_change,
                height=28,
                font=make_ui_font(12),
            )
            self.team_mode_switch.pack(side="left", padx=(4, 0))

        actions = ctk.CTkFrame(toolbar, fg_color="transparent")
        actions.pack(side="right", padx=(0, 0 if scrollbar_width is None else scrollbar_width + 3))

        preset_label_text = {
            "nicknames": "Team:",
            "weights": "Weights:",
            "strengths": "Strength:",
        }[category]
        preset_label = ctk.CTkLabel(
            actions,
            text=preset_label_text,
            font=make_ui_font(12),
        )
        preset_label.pack(side="left", padx=(0, 5))

        preset_var = ctk.StringVar(master=self)
        initial_values = (
            [DEFAULT_PRESET_NAME]
            if self._has_builtin_default_preset(category)
            else [EMPTY_PRESETS_LABEL]
        )
        preset_menu = ctk.CTkOptionMenu(
            actions,
            variable=preset_var,
            values=initial_values,
            width=180,
            font=make_ui_font(12),
            dynamic_resizing=False,
            command=lambda name: self._load_selected_preset(category, name),
        )
        preset_menu.pack(side="left", padx=(0, 4))

        status_label = ctk.CTkLabel(
            actions,
            text="Default",
            width=64,
            height=26,
            corner_radius=6,
            fg_color="#343449",
            text_color=PRESET_STATUS_COLORS["Default"],
            font=make_ui_font(11, "bold"),
        )
        status_label.pack(side="left", padx=(0, 4))

        save_button = ctk.CTkButton(
            actions,
            text="Save",
            width=58,
            height=28,
            font=make_ui_font(12),
            command=lambda: self._prompt_save_preset(category),
        )
        save_button.pack(side="left", padx=(0, 4))

        clear_button = None
        if category == "nicknames":
            clear_button = ctk.CTkButton(
                actions,
                text="Clear",
                width=58,
                height=28,
                font=make_ui_font(12),
                fg_color="#8B3030",
                hover_color="#A83A3A",
                command=self._confirm_clear_nicknames,
            )
            clear_button.pack(side="left", padx=(0, 4))

        reset_button = None
        if category in ("weights", "strengths"):
            reset_command = (
                self._confirm_reset_weights
                if category == "weights"
                else self._confirm_reset_strengths
            )
            reset_button = ctk.CTkButton(
                actions,
                text="Reset",
                width=58,
                height=28,
                font=make_ui_font(12),
                fg_color="#8B3030",
                hover_color="#A83A3A",
                command=reset_command,
            )
            reset_button.pack(side="left", padx=(0, 4))

        edit_button = ctk.CTkButton(
            actions,
            text="Edit",
            width=58,
            height=28,
            font=make_ui_font(12),
            command=lambda: self._show_edit_preset_dialog(category),
        )
        edit_button.pack(side="left")

        self.preset_controls[category] = {
            "toolbar": toolbar,
            "label": preset_label,
            "variable": preset_var,
            "menu": preset_menu,
            "status_label": status_label,
            "save_button": save_button,
            "edit_button": edit_button,
            "actions": actions,
            "scrollbar_width": scrollbar_width,
        }
        if clear_button is not None:
            self.preset_controls[category]["clear_button"] = clear_button
        if reset_button is not None:
            self.preset_controls[category]["reset_button"] = reset_button
        self._refresh_preset_controls(category)

    def _preset_right_padding(self, scrollbar_width):
        if scrollbar_width is None:
            return 0
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        return round((scrollbar_width + 3) * scale)

    def _update_weight_preset_alignment(self):
        for category in ("weights", "strengths"):
            controls = self.preset_controls.get(category)
            if controls is not None and controls["scrollbar_width"] is not None:
                controls["actions"].pack_configure(
                    padx=(0, self._preset_right_padding(controls["scrollbar_width"]))
                )

    @staticmethod
    def _has_builtin_default_preset(category):
        return category == "strengths"

    def _validate_preset_name_for_category(self, category, name):
        PresetStore._validate_name(name)
        if self._has_builtin_default_preset(category) and name == DEFAULT_PRESET_NAME:
            raise ValueError(f"'{DEFAULT_PRESET_NAME}' is reserved for the built-in default preset.")

    def _refresh_preset_controls(self, category, selected=None):
        controls = self.preset_controls[category]
        try:
            names = self.preset_store.list_names(category)
        except (OSError, ValueError) as error:
            messagebox.showerror("Preset error", str(error), parent=self)
            names = []

        if self._has_builtin_default_preset(category):
            all_values = [DEFAULT_PRESET_NAME, *names]
            controls["menu"].configure(values=all_values, state="normal")
            current = selected or controls["variable"].get()
            if current not in all_values:
                try:
                    remembered = self.preset_store.get_last_selected(category)
                except (OSError, ValueError) as error:
                    messagebox.showerror("Preset error", str(error), parent=self)
                    remembered = None
                current = remembered if remembered in names else DEFAULT_PRESET_NAME
            controls["variable"].set(current)
            controls["edit_button"].configure(
                state="normal" if current in names else "disabled"
            )
            return

        if not names:
            controls["menu"].configure(values=[EMPTY_PRESETS_LABEL], state="disabled")
            controls["variable"].set(EMPTY_PRESETS_LABEL)
            controls["edit_button"].configure(state="disabled")
            return

        controls["menu"].configure(values=names, state="normal")
        current = selected or controls["variable"].get()
        if current not in names:
            try:
                remembered = self.preset_store.get_last_selected(category)
            except (OSError, ValueError) as error:
                messagebox.showerror("Preset error", str(error), parent=self)
                remembered = None
            current = remembered if remembered in names else names[0]
        controls["variable"].set(current if current in names else names[0])
        controls["edit_button"].configure(state="normal")

    def _is_versus_mode(self):
        return self.team_mode_var.get() == "2 Teams (Versus)"

    def _get_team_b_names(self):
        if self.team_b_player_entries:
            return [entry.get() for entry in self.team_b_player_entries]
        return list(self._team_b_names)

    def _set_team_b_names(self, names):
        self._team_b_names = list(names)
        for entry, name in zip(self.team_b_player_entries, self._team_b_names):
            self._set_entry_text(entry, name)

    def _default_preset_value(self, category):
        if category == "nicknames":
            return [""] * (8 if self._is_versus_mode() else 4)
        if category == "weights":
            return CHARACTERS
        if category == "strengths":
            return dict(CAREER_STRENGTH)
        raise ValueError(f"Unknown preset category: {category}")

    def _set_preset_status_baseline(self, category, state, value=None):
        baseline = self._capture_preset(category) if value is None else value
        self._preset_status_baselines[category] = deepcopy(baseline)
        self._preset_status_baseline_states[category] = state
        self._update_preset_status(category)

    def _update_preset_status(self, category):
        if (
            self._preset_status_update_in_progress
            or category not in self._preset_status_baselines
        ):
            return

        current = self._capture_preset(category)
        baseline = self._preset_status_baselines[category]
        if current == baseline:
            state = self._preset_status_baseline_states[category]
        elif current == self._default_preset_value(category):
            state = "Default"
        else:
            state = "Modified"

        self.preset_controls[category]["status_label"].configure(
            text=state,
            text_color=PRESET_STATUS_COLORS[state],
        )

    def _restore_saved_presets(self):
        for category in PRESET_CATEGORIES:
            try:
                name = self.preset_store.get_last_selected(category)
            except (OSError, ValueError) as error:
                messagebox.showerror("Unable to restore settings", str(error), parent=self)
                continue
            if name is None:
                continue
            self.preset_controls[category]["variable"].set(name)
            self._load_selected_preset(category, remember=False)

    def _selected_preset_name(self, category):
        name = self.preset_controls[category]["variable"].get()
        if name == EMPTY_PRESETS_LABEL:
            return None
        if self._has_builtin_default_preset(category) and name == DEFAULT_PRESET_NAME:
            return None
        return name

    def _capture_preset(self, category):
        if category == "nicknames":
            names = [entry.get() for entry in self.player_entries]
            if self._is_versus_mode():
                names.extend(self._get_team_b_names())
            return names
        if category == "weights":
            return self.get_current_weights()
        if category == "strengths":
            return self.get_current_strengths()
        raise ValueError(f"Unknown preset category: {category}")

    @staticmethod
    def _set_entry_text(entry, value):
        entry.delete(0, tk.END)
        entry.insert(0, value)
        if not value and entry.cget("placeholder_text") is not None:
            entry.configure(placeholder_text=entry.cget("placeholder_text"))

    def _apply_preset(self, category, value):
        if category == "nicknames":
            if (
                not isinstance(value, list)
                or len(value) not in (4, 8)
                or not all(isinstance(name, str) for name in value)
            ):
                raise ValueError("Nickname configuration must contain 4 or 8 player names.")
            if len(value) == 8 and not self._is_versus_mode():
                self._set_team_mode("2 Teams (Versus)")
            self._preset_status_update_in_progress = True
            try:
                for entry, name in zip(self.player_entries, value[:4]):
                    self._set_entry_text(entry, name)
                if self._is_versus_mode():
                    team_b_values = value[4:8] if len(value) == 8 else ["", "", "", ""]
                    self._set_team_b_names(team_b_values)
            finally:
                self._preset_status_update_in_progress = False
            self._update_preset_status(category)
            return

        if category == "strengths":
            if not isinstance(value, dict) or set(value) != set(self.strength_entries):
                raise ValueError("Career strength configuration does not match the available careers.")

            validated_strengths = {}
            for career_name in self.strength_entries:
                strength = value[career_name]
                if (
                    type(strength) is not int
                    or not CAREER_STRENGTH_MIN <= strength <= CAREER_STRENGTH_MAX
                ):
                    raise ValueError(
                        f"Strength for {career_name} must be an integer from "
                        f"{CAREER_STRENGTH_MIN} to {CAREER_STRENGTH_MAX}."
                    )
                validated_strengths[career_name] = strength

            self._preset_status_update_in_progress = True
            try:
                for career_name, strength in validated_strengths.items():
                    self.strength_controls[career_name].set_value(strength)
            finally:
                self._preset_status_update_in_progress = False
            self._update_preset_status(category)
            return

        if category != "weights":
            raise ValueError(f"Unknown preset category: {category}")
        if not isinstance(value, dict) or set(value) != set(self.weight_entries):
            raise ValueError("Weight configuration does not match the available characters.")

        validated_weights = {}
        for character, entries in self.weight_entries.items():
            character_data = value[character]
            if (
                not isinstance(character_data, dict)
                or set(character_data) != {"weight", "classes"}
                or not isinstance(character_data["classes"], dict)
                or set(character_data["classes"]) != set(entries["classes"])
            ):
                raise ValueError(f"Invalid weight configuration for {character}.")

            weights = {"weight": character_data["weight"], "classes": {}}
            values = [weights["weight"], *character_data["classes"].values()]
            if any(type(weight) is not int or not 0 <= weight <= 100 for weight in values):
                raise ValueError(f"Weights for {character} must be integers from 0 to 100.")
            weights["classes"] = character_data["classes"].copy()
            validated_weights[character] = weights

        self._preset_status_update_in_progress = True
        try:
            for character, weights in validated_weights.items():
                self.weight_controls[character]["weight"].set_value(weights["weight"])
                for class_name, weight in weights["classes"].items():
                    self.weight_controls[character]["classes"][class_name].set_value(weight)
        finally:
            self._preset_status_update_in_progress = False
        self._update_preset_status(category)

    def _confirm_reset_weights(self):
        if not messagebox.askyesno(
            "Reset weights",
            "Restore all character and career weights to their defaults? Saved presets will not be changed.",
            parent=self,
        ):
            return False
        self._apply_preset("weights", CHARACTERS)
        self._set_preset_status_baseline(
            "weights",
            "Default",
            self._default_preset_value("weights"),
        )
        return True

    def _confirm_reset_strengths(self):
        if not messagebox.askyesno(
            "Reset career strengths",
            "Restore all career strengths to their defaults? Saved presets will not be changed.",
            parent=self,
        ):
            return False
        self._apply_preset("strengths", CAREER_STRENGTH)
        self._refresh_preset_controls("strengths", selected=DEFAULT_PRESET_NAME)
        try:
            self.preset_store.mark_selected("strengths", None)
        except (KeyError, OSError, TypeError, ValueError):
            pass
        self._set_preset_status_baseline(
            "strengths",
            "Default",
            self._default_preset_value("strengths"),
        )
        return True

    def _confirm_clear_nicknames(self):
        if not messagebox.askyesno(
            "Clear player names",
            "Clear all player name fields? Saved nickname presets will not be changed.",
            parent=self,
        ):
            return False
        for idx, entry in enumerate(self.player_entries):
            self._set_entry_text(entry, "")
            self._team_a_names_locked[idx] = False
            self._team_a_results[idx] = None
            if idx < len(self.result_labels):
                self._set_result_label(self.result_labels[idx], "—", "#8A8A9B")
                self._sync_slot_controls("team_a", idx)
        if self._is_versus_mode():
            self._set_team_b_names(["", "", "", ""])
            for idx in range(4):
                self._team_b_locked[idx] = False
                self._team_b_results[idx] = None
                if idx < len(self.team_b_result_labels):
                    self._set_result_label(self.team_b_result_labels[idx], "—", "#8A8A9B")
                    self._sync_slot_controls("team_b", idx)
            self._strength_summary_text = None
            if self._strength_summary_label is not None:
                self._strength_summary_label.configure(
                    text="Team Strength: Roll to compare teams",
                    text_color="#B8B8C8",
                )
        self._last_roll_state = None
        self._update_used_seed_display(None)
        if hasattr(self, "copy_results_button"):
            self.copy_results_button.configure(state="disabled")
        self._set_preset_status_baseline(
            "nicknames",
            "Default",
            self._default_preset_value("nicknames"),
        )
        return True

    def _prompt_save_preset(self, category):
        titles = {
            "nicknames": "Save nickname layout",
            "weights": "Save weight setup",
            "strengths": "Save career strength setup",
        }
        name = simpledialog.askstring(titles[category], "Configuration name:", parent=self)
        if name is None:
            return
        name = name.strip()
        try:
            self._validate_preset_name_for_category(category, name)
            existing_names = self.preset_store.list_names(category)
        except (OSError, ValueError) as error:
            messagebox.showerror("Preset error", str(error), parent=self)
            return

        overwrite = name in existing_names
        if overwrite and not messagebox.askyesno(
            "Overwrite configuration?",
            f"A configuration named '{name}' already exists. Replace it?",
            parent=self,
        ):
            return
        self._save_current_preset(category, name, overwrite=overwrite)

    def _save_current_preset(self, category, name, overwrite=False, dialog_parent=None):
        try:
            self._validate_preset_name_for_category(category, name)
            saved = self.preset_store.save(
                category,
                name,
                self._capture_preset(category),
                overwrite=overwrite,
            )
        except (OSError, TypeError, ValueError) as error:
            messagebox.showerror("Preset error", str(error), parent=dialog_parent or self)
            return False

        if not saved:
            messagebox.showerror(
                "Preset error",
                f"A configuration named '{name}' already exists.",
                parent=dialog_parent or self,
            )
            return False

        self._refresh_preset_controls(category, selected=name)
        self._set_preset_status_baseline(category, "Saved")
        return True

    def _load_selected_preset(self, category, name=None, remember=True):
        if name is None:
            name = self._selected_preset_name(category)
        else:
            self.preset_controls[category]["variable"].set(name)

        if self._has_builtin_default_preset(category) and (
            name is None or name == DEFAULT_PRESET_NAME
        ):
            self._apply_preset(category, self._default_preset_value(category))
            self._set_preset_status_baseline(
                category,
                "Default",
                self._default_preset_value(category),
            )
            self.preset_controls[category]["edit_button"].configure(state="disabled")
            if remember:
                try:
                    self.preset_store.mark_selected(category, None)
                except (KeyError, OSError, TypeError, ValueError) as error:
                    messagebox.showerror(
                        "Settings loaded but not remembered",
                        f"'{DEFAULT_PRESET_NAME}' was loaded, but the selection could not be saved for the next session:\n{error}",
                        parent=self,
                    )
            return True

        if name is None:
            messagebox.showwarning("No configuration selected", "Select a configuration to load.", parent=self)
            return False

        legacy_strengths = None
        try:
            value = self.preset_store.get(category, name)
            if category == "strengths" and isinstance(value, dict):
                normalized_strengths = {
                    career: (
                        CAREER_STRENGTH_MIN
                        if type(strength) is int and strength == 0
                        else strength
                    )
                    for career, strength in value.items()
                }
                if normalized_strengths != value:
                    legacy_strengths = value
                    value = normalized_strengths
            self._apply_preset(category, value)
        except KeyError as error:
            messagebox.showwarning("Preset not found", str(error), parent=self)
            self._refresh_preset_controls(category)
            return False
        except (OSError, TypeError, ValueError) as error:
            messagebox.showerror("Unable to load configuration", str(error), parent=self)
            return False

        self.preset_controls[category]["edit_button"].configure(state="normal")
        if legacy_strengths is None:
            self._set_preset_status_baseline(category, "Saved")
        else:
            self._set_preset_status_baseline(
                category,
                "Modified",
                value=legacy_strengths,
            )
        if remember:
            try:
                self.preset_store.mark_selected(category, name)
            except (KeyError, OSError, TypeError, ValueError) as error:
                messagebox.showerror(
                    "Settings loaded but not remembered",
                    f"'{name}' was loaded, but the selection could not be saved for the next session:\n{error}",
                    parent=self,
                )
        return True

    def _show_edit_preset_dialog(self, category):
        name = self._selected_preset_name(category)
        if name is None:
            messagebox.showwarning("No configuration selected", "Select a configuration to edit.", parent=self)
            return
        try:
            self.preset_store.get(category, name)
        except KeyError as error:
            messagebox.showwarning("Preset not found", str(error), parent=self)
            self._refresh_preset_controls(category)
            return
        except (OSError, ValueError) as error:
            messagebox.showerror("Preset error", str(error), parent=self)
            return

        titles = {
            "nicknames": "Edit nickname layout",
            "weights": "Edit weight setup",
            "strengths": "Edit career strength setup",
        }
        title = titles[category]
        dialog = ctk.CTkToplevel(self)
        dialog.title(title)
        dialog.transient(self)
        dialog.resizable(False, False)

        dialog_content = ctk.CTkFrame(dialog, fg_color="transparent")
        dialog_content.pack(fill="both", expand=True, padx=16, pady=14)

        ctk.CTkLabel(
            dialog_content,
            text="Configuration name:",
            font=make_ui_font(14, "bold"),
        ).pack(pady=(0, 6))

        name_entry = ctk.CTkEntry(dialog_content, width=280)
        name_entry.insert(0, name)
        name_entry.pack(pady=(0, 12))

        button_row = ctk.CTkFrame(dialog_content, fg_color="transparent")
        button_row.pack()

        def overwrite_preset():
            new_name = name_entry.get().strip()
            try:
                self._validate_preset_name_for_category(category, new_name)
                existing_names = self.preset_store.list_names(category)
            except (OSError, ValueError) as error:
                messagebox.showerror("Preset error", str(error), parent=dialog)
                return

            overwrite_target = new_name != name and new_name in existing_names
            if overwrite_target and not messagebox.askyesno(
                "Overwrite configuration?",
                f"A configuration named '{new_name}' already exists. Replace it?",
                parent=dialog,
            ):
                return

            try:
                saved = self.preset_store.rename(
                    category,
                    name,
                    new_name,
                    self._capture_preset(category),
                    overwrite=overwrite_target,
                )
            except (KeyError, OSError, TypeError, ValueError) as error:
                messagebox.showerror("Preset error", str(error), parent=dialog)
                return

            if not saved:
                messagebox.showerror(
                    "Preset error",
                    f"A configuration named '{new_name}' already exists.",
                    parent=dialog,
                )
                return

            self._refresh_preset_controls(category, selected=new_name)
            self._set_preset_status_baseline(category, "Saved")
            dialog.destroy()

        def delete_preset():
            if not messagebox.askyesno(
                "Delete configuration?",
                f"Delete '{name}'?",
                parent=dialog,
            ):
                return
            try:
                deleted = self.preset_store.delete(category, name)
            except (OSError, ValueError) as error:
                messagebox.showerror("Preset error", str(error), parent=dialog)
                return
            if not deleted:
                messagebox.showwarning("Preset not found", f"'{name}' no longer exists.", parent=dialog)
            if self._has_builtin_default_preset(category):
                self._refresh_preset_controls(category, selected=DEFAULT_PRESET_NAME)
            else:
                self._refresh_preset_controls(category)
            self._set_preset_status_baseline(
                category,
                "Default",
                self._default_preset_value(category),
            )
            dialog.destroy()

        ctk.CTkButton(
            button_row,
            text="Overwrite",
            width=110,
            command=overwrite_preset,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            button_row,
            text="Delete",
            width=90,
            fg_color="#8B3030",
            hover_color="#A83A3A",
            command=delete_preset,
        ).pack(side="left")

        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - dialog.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{x}+{y}")
        dialog.grab_set()
        name_entry.focus_set()
        dialog.focus_force()
        return dialog

    def _get_icon(self, icon_stem, size=(20, 20), gap=6):
        if not icon_stem:
            return None
        cache_key = (icon_stem, size, gap)
        if cache_key in self._icon_cache:
            return self._icon_cache[cache_key]

        icon_path = ICONS_DIR / f"{icon_stem}.png"
        if not icon_path.is_file():
            self._icon_cache[cache_key] = None
            return None

        try:
            icon = TkIconImage(self, icon_path, size=size, gap=gap)
        except tk.TclError:
            icon = None
        self._icon_cache[cache_key] = icon
        return icon

    def _get_character_icon(self, char_name, size=(22, 22)):
        return self._get_icon(CHARACTER_ICON_FILES.get(char_name), size=size)

    def _get_career_icon(self, char_name, cls_name, size=(20, 20)):
        icon_stem = CAREER_ICON_FILES.get(cls_name)
        if icon_stem is None:
            icon_stem = CHARACTER_ICON_FILES.get(char_name)
        return self._get_icon(icon_stem, size=size)

    @staticmethod
    def _set_result_label(label, text, text_color, icon=None):
        label.configure(text=text, text_color=text_color)
        if icon is not None:
            label.configure(image=icon, compound="left")
        else:
            label.configure(image=None)
            label._label.configure(image="")

    def _create_weight_toggle_button(
        self,
        parent,
        variable,
        weight_slider=None,
        active_progress_color="#FFD700",
        active_button_color="#FFA500",
        active_value_color="#FFD700",
    ):
        enabled = variable.get() > 0
        last_enabled_value = variable.get() if enabled else 100

        def toggle_weight():
            nonlocal last_enabled_value
            current_value = variable.get()
            if current_value > 0:
                last_enabled_value = current_value
                value = 0
            else:
                value = last_enabled_value
            if weight_slider is None:
                variable.set(value)
            else:
                weight_slider.set_value(value)

        button = ctk.CTkButton(
            parent,
            text="On" if enabled else "Off",
            width=52,
            height=28,
            font=make_ui_font(10, "bold"),
            fg_color="#2E5A44" if enabled else "#4A4A60",
            hover_color="#3B7357" if enabled else "#5B5B75",
            command=toggle_weight,
        )

        def update_button(*_args):
            nonlocal last_enabled_value
            enabled = variable.get() > 0
            if enabled:
                last_enabled_value = variable.get()
            button.configure(
                text="On" if enabled else "Off",
                fg_color="#2E5A44" if enabled else "#4A4A60",
                hover_color="#3B7357" if enabled else "#5B5B75",
            )
            if weight_slider is not None:
                progress_color = (
                    active_progress_color if enabled else "#8B8B95"
                )
                button_color = active_button_color if enabled else "#A0A0AA"
                track_color = "#3a3a4e" if enabled else "#555560"
                value_color = active_value_color if enabled else "#8B8B95"
                weight_slider.progress_color = progress_color
                weight_slider.button_color = button_color
                weight_slider.slider.configure(
                    progress_color=progress_color,
                    button_color=button_color,
                    fg_color=track_color,
                )
                weight_slider.value_entry.configure(
                    border_color=value_color,
                    text_color=value_color,
                )
            self._update_preset_status("weights")

        variable.trace_add("write", update_button)
        if weight_slider is not None:
            update_button()
        return button

    def setup_weights_tab(self, parent):
        """Tab for managing character and class weights using styled sliders."""
        container = ctk.CTkScrollableFrame(parent)
        self.weight_scroll_frame = container
        scrollbar_width = container._scrollbar.cget("width")
        self._setup_preset_controls(
            parent,
            "weights",
            scrollbar_width=scrollbar_width,
        )
        container.pack(fill="both", expand=True, padx=6, pady=6)

        for char_name, data in CHARACTERS.items():
            # Character section frame with subtle border effect
            char_frame = ctk.CTkFrame(container, corner_radius=12, fg_color="#2a2a3e")
            char_frame.pack(fill="x", pady=4, padx=4)

            # Character name and weight row
            header_row = ctk.CTkFrame(char_frame, fg_color="transparent")
            header_row.pack(fill="x", padx=12, pady=(6, 4))

            ctk.CTkLabel(
                header_row,
                text=f"{char_name}",
                font=make_ui_font(16, "bold"),
                anchor="w",
                fg_color="transparent",
                image=self._get_character_icon(char_name),
                compound="left",
                width=216
            ).grid(row=0, column=0, sticky="w")
            header_row.grid_columnconfigure(1, weight=1)

            # Character weight slider with value display
            char_weight_var = tk.IntVar(value=data["weight"])
            self.weight_entries[char_name] = {"weight": char_weight_var}

            char_slider = StyledSlider(
                header_row,
                variable=char_weight_var,
                from_=0, to=100,
                width=420,
                progress_color="#FFD700",
                button_color="#FFA500",
                font_size=13
            )
            char_slider.grid(row=0, column=1, sticky="ew", padx=(8, 0))
            char_toggle_button = self._create_weight_toggle_button(
                header_row,
                char_weight_var,
                weight_slider=char_slider,
            )
            char_toggle_button.grid(row=0, column=2, sticky="e", padx=(8, 0))

            classes_frame = ctk.CTkFrame(char_frame, fg_color="transparent")
            collapse_button = ctk.CTkButton(
                header_row,
                text="−",
                width=30,
                height=28,
                font=make_ui_font(14, "bold"),
                fg_color="#36364D",
                hover_color="#50506A",
            )
            collapse_button.grid(row=0, column=3, sticky="e", padx=(6, 0))

            def toggle_careers(frame=classes_frame, button=collapse_button):
                if frame.winfo_manager():
                    frame.pack_forget()
                    button.configure(text="+")
                else:
                    frame.pack(fill="x", padx=12, pady=(0, 6))
                    button.configure(text="−")

            collapse_button.configure(command=toggle_careers)

            self.weight_controls[char_name] = {
                "weight": char_slider,
                "weight_toggle": char_toggle_button,
                "collapse_button": collapse_button,
                "classes_frame": classes_frame,
                "classes": {},
                "class_toggle_buttons": {},
            }

            class_vars = {}
            for idx, (cls_name, cls_weight) in enumerate(data["classes"].items()):
                row_bg = "#35354d" if idx % 2 == 0 else "#2f2f47"
                row = ctk.CTkFrame(classes_frame, fg_color=row_bg, corner_radius=6)
                row.pack(fill="x")
                row.grid_columnconfigure(0, weight=1)

                cls_var = tk.IntVar(value=cls_weight)
                class_vars[cls_name] = cls_var

                cls_slider = StyledSlider(
                    row,
                    variable=cls_var,
                    from_=0, to=100,
                    width=350,
                    progress_color="#4CAF50",
                    button_color="#8BC34A",
                    label_text=f"{cls_name}",
                    label_image=self._get_career_icon(char_name, cls_name),
                    label_width=216,
                    font_size=13
                )
                cls_slider.grid(row=0, column=0, sticky="ew")
                class_toggle_button = self._create_weight_toggle_button(
                    row,
                    cls_var,
                    weight_slider=cls_slider,
                    active_progress_color="#4CAF50",
                    active_button_color="#8BC34A",
                )
                class_toggle_button.grid(row=0, column=1, sticky="e", padx=(8, 0))
                ctk.CTkFrame(
                    row,
                    fg_color="transparent",
                    width=30,
                    height=28,
                ).grid(row=0, column=2, padx=(6, 0))
                self.weight_controls[char_name]["classes"][cls_name] = cls_slider
                self.weight_controls[char_name]["class_toggle_buttons"][cls_name] = (
                    class_toggle_button
                )

            self.weight_entries[char_name]["classes"] = class_vars
            classes_frame.pack(fill="x", padx=12, pady=(0, 6))

    def setup_strength_tab(self, parent):
        """Tab for customizing career strength ratings with preset support."""
        container = ctk.CTkScrollableFrame(parent)
        self.strength_scroll_frame = container
        scrollbar_width = container._scrollbar.cget("width")
        self._setup_preset_controls(
            parent,
            "strengths",
            scrollbar_width=scrollbar_width,
        )
        container.pack(fill="both", expand=True, padx=6, pady=6)

        for char_name, data in CHARACTERS.items():
            char_frame = ctk.CTkFrame(container, corner_radius=12, fg_color="#2a2a3e")
            char_frame.pack(fill="x", pady=4, padx=4)

            header_row = ctk.CTkFrame(char_frame, fg_color="transparent")
            header_row.pack(fill="x", padx=12, pady=(6, 4))

            ctk.CTkLabel(
                header_row,
                text=f"{char_name}",
                font=make_ui_font(16, "bold"),
                anchor="w",
                fg_color="transparent",
                image=self._get_character_icon(char_name),
                compound="left",
                width=216,
            ).grid(row=0, column=0, sticky="w")
            header_row.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(
                header_row,
                text=f"Strength ({CAREER_STRENGTH_MIN}–{CAREER_STRENGTH_MAX})",
                font=make_ui_font(11),
                text_color="#A8A8B8",
                anchor="e",
            ).grid(row=0, column=1, sticky="e")

            classes_frame = ctk.CTkFrame(char_frame, fg_color="transparent")
            classes_frame.pack(fill="x", padx=12, pady=(0, 6))

            for idx, cls_name in enumerate(data["classes"]):
                row_bg = "#35354d" if idx % 2 == 0 else "#2f2f47"
                row = ctk.CTkFrame(classes_frame, fg_color=row_bg, corner_radius=6)
                row.pack(fill="x")

                strength_var = tk.IntVar(value=CAREER_STRENGTH.get(cls_name, 1))
                strength_var.trace_add(
                    "write",
                    lambda *_args: self._update_preset_status("strengths"),
                )
                self.strength_entries[cls_name] = strength_var

                strength_slider = StyledSlider(
                    row,
                    variable=strength_var,
                    from_=CAREER_STRENGTH_MIN,
                    to=CAREER_STRENGTH_MAX,
                    width=350,
                    progress_color="#5DA9E9",
                    button_color="#7CC6FE",
                    label_text=f"{cls_name}",
                    label_image=self._get_career_icon(char_name, cls_name),
                    label_width=216,
                    font_size=13,
                    number_of_steps=CAREER_STRENGTH_MAX - CAREER_STRENGTH_MIN,
                )
                strength_slider.pack(fill="x")
                self.strength_controls[cls_name] = strength_slider

    def _build_team_section(
        self,
        parent,
        heading_text,
        start_player_number,
        entries_list,
        results_list,
        team_key,
        lock_buttons_list,
        reroll_buttons_list,
    ):
        section_frame = ctk.CTkFrame(parent)
        section_frame.grid_columnconfigure(0, weight=1)

        header_frame = ctk.CTkFrame(
            section_frame,
            fg_color="transparent",
            corner_radius=12,
        )
        header_frame.grid(row=0, column=0, pady=(6, 4))

        ctk.CTkLabel(header_frame, text="", width=64).grid(row=0, column=0, padx=(0, 4))
        heading_label = ctk.CTkLabel(
            header_frame,
            text=heading_text,
            font=make_ui_font(13, "bold"),
            width=self._team_player_name_width,
            anchor="center",
        )
        heading_label.grid(row=0, column=1, padx=(4, 6))

        ctk.CTkLabel(
            header_frame,
            text="Randomized Career",
            font=make_ui_font(13, "bold"),
            width=self._team_result_width,
            anchor="center",
        ).grid(row=0, column=2, sticky="ew", padx=(4, 4))
        ctk.CTkLabel(
            header_frame,
            text="Slot",
            font=make_ui_font(12, "bold"),
            text_color="#A8A8B8",
            width=81,
            anchor="center",
        ).grid(row=0, column=3, columnspan=2, padx=(2, 0))
        ctk.CTkFrame(
            header_frame,
            height=1,
            fg_color="#464657",
            corner_radius=0,
        ).grid(row=1, column=0, columnspan=5, sticky="ew", pady=(4, 0))

        for offset in range(4):
            player_frame = ctk.CTkFrame(section_frame, corner_radius=12, fg_color="#2a2a3e")
            player_frame.grid(row=offset + 1, column=0, sticky="ew", pady=2)

            inner_row = ctk.CTkFrame(player_frame, fg_color="transparent")
            inner_row.pack(pady=4)

            ctk.CTkLabel(
                inner_row,
                text=f"Player {start_player_number + offset}:",
                width=64,
            ).grid(row=0, column=0, padx=(0, 4))
            entry = ctk.CTkEntry(
                inner_row,
                placeholder_text="Enter name...",
                width=self._team_player_name_width,
            )
            entry.grid(row=0, column=1, padx=(4, 6))
            entries_list.append(entry)
            entry.bind(
                "<KeyRelease>",
                lambda _event: self._update_preset_status("nicknames"),
                add="+",
            )
            for sequence in ("<<Paste>>", "<<Cut>>"):
                entry.bind(
                    sequence,
                    lambda _event: self.after_idle(
                        self._update_preset_status,
                        "nicknames",
                    ),
                    add="+",
                )

            result_label = ctk.CTkLabel(
                inner_row,
                text="—",
                font=self._team_result_font,
                fg_color="#35354d",
                text_color="#8A8A9B",
                corner_radius=6,
                width=self._team_result_width,
                anchor="w",
                padx=6,
            )
            result_label.grid(row=0, column=2, sticky="ew", padx=(4, 4))
            results_list.append(result_label)

            lock_button = ctk.CTkButton(
                inner_row,
                text="Lock",
                width=50,
                height=26,
                font=make_ui_font(11, "bold"),
                fg_color="#35354d",
                hover_color="#464664",
                text_color="#D9D9E5",
                state="disabled",
                command=lambda team=team_key, slot=offset: self.toggle_slot_lock(team, slot),
            )
            lock_button.grid(row=0, column=3, padx=(2, 3))
            lock_buttons_list.append(lock_button)

            reroll_button = ctk.CTkButton(
                inner_row,
                text="↻",
                width=28,
                height=26,
                font=make_ui_font(14, "bold"),
                fg_color="#35354d",
                hover_color="#464664",
                text_color="#FFD700",
                command=lambda team=team_key, slot=offset: self.reroll_slot(team, slot),
            )
            reroll_button.grid(row=0, column=4)
            reroll_buttons_list.append(reroll_button)

        return section_frame, heading_label

    def _bind_team_scroll(self, widget):
        widget.bind("<MouseWheel>", self._on_team_mousewheel, add="+")
        widget.bind("<Button-4>", self._on_team_mousewheel, add="+")
        widget.bind("<Button-5>", self._on_team_mousewheel, add="+")
        for child in widget.winfo_children():
            self._bind_team_scroll(child)

    def _on_team_mousewheel(self, event):
        if not self._team_scrollbar_visible:
            return
        if event.num == 4 or (getattr(event, "delta", 0) > 0):
            self.team_canvas.yview_scroll(-1, "units")
        elif event.num == 5 or (getattr(event, "delta", 0) < 0):
            self.team_canvas.yview_scroll(1, "units")

    def _update_team_viewport(self, _event=None):
        if not hasattr(self, "team_canvas"):
            return
        canvas_width = self.team_canvas.winfo_width()
        canvas_height = self.team_canvas.winfo_height()
        if canvas_width <= 1 or canvas_height <= 1:
            return

        self.team_canvas.itemconfigure(self._team_content_window, width=canvas_width)
        content_height = self.team_content_frame.winfo_reqheight()
        show_scrollbar = content_height > canvas_height
        if show_scrollbar != self._team_scrollbar_visible:
            self._team_scrollbar_visible = show_scrollbar
            if show_scrollbar:
                self.team_scrollbar.grid(row=0, column=1, sticky="ns", pady=4)
            else:
                self.team_scrollbar.grid_remove()

        if show_scrollbar:
            self.team_canvas.coords(self._team_content_window, 0, 0)
            self.team_canvas.configure(
                scrollregion=(0, 0, canvas_width, content_height),
            )
        else:
            y = max(0, (canvas_height - content_height) / 2)
            self.team_canvas.coords(self._team_content_window, 0, y)
            self.team_canvas.configure(
                scrollregion=(0, 0, canvas_width, canvas_height),
            )
            self.team_canvas.yview_moveto(0)

    def _on_team_mode_change(self, selected_mode):
        self._set_team_mode(selected_mode)

    def _set_team_mode(self, mode):
        if mode not in TEAM_MODES:
            raise ValueError(f"Unknown team mode: {mode}")
        self.team_mode_var.set(mode)
        if not hasattr(self, "team_content_frame"):
            return

        if mode == "2 Teams (Versus)":
            self.team_a_heading_label.configure(text="Team A (up to 4)")
            if self._team_b_frame is None:
                self.team_b_player_entries = []
                self.team_b_result_labels = []
                self.team_b_lock_buttons = []
                self.team_b_reroll_buttons = []
                self._team_b_frame, _ = self._build_team_section(
                    self.team_content_frame,
                    "Team B (up to 4)",
                    5,
                    self.team_b_player_entries,
                    self.team_b_result_labels,
                    "team_b",
                    self.team_b_lock_buttons,
                    self.team_b_reroll_buttons,
                )
                self._team_b_frame.pack(
                    fill="x",
                    pady=(0, 8),
                    padx=6,
                    before=self.seed_frame,
                )
                self._set_team_b_names(self._team_b_names)
                for idx, (label, saved_result) in enumerate(zip(
                    self.team_b_result_labels,
                    self._team_b_results,
                )):
                    if saved_result is None:
                        self._set_result_label(label, "—", "#8A8A9B")
                    else:
                        char, cls = saved_result[:2]
                        self._set_result_label(
                            label,
                            f"{char} - {cls}",
                            "#FFD700",
                            icon=self._get_career_icon(char, cls),
                        )
                    self._sync_slot_controls("team_b", idx)
                self._bind_team_scroll(self._team_b_frame)

            if not self.team_options_row.winfo_manager():
                self.team_options_row.pack(
                    pady=(6, 2),
                    before=self.used_seed_row,
                )

            if self._balance_checkbox is None:
                self._balance_checkbox = ctk.CTkCheckBox(
                    self.team_options_row,
                    text="Balance team strength",
                    variable=self.balance_strength_var,
                    font=make_ui_font(12, "bold"),
                    fg_color="#FFD700",
                    hover_color="#FFC000",
                    checkmark_color="#333333",
                )
                self._balance_checkbox.pack(side="left", padx=(16, 0))

            if self._strength_menu_button is None:
                self._strength_menu_button = ctk.CTkButton(
                    self.team_options_row,
                    text="Edit Strength",
                    width=96,
                    height=26,
                    font=make_ui_font(12),
                    fg_color="#35354d",
                    hover_color="#464664",
                    command=lambda: self.tabview.set("Career Strength"),
                )
                self._strength_menu_button.pack(side="left", padx=(10, 0))

            if self._strength_summary_label is None:
                self._strength_summary_label = ctk.CTkLabel(
                    self.team_content_frame,
                    text=self._strength_summary_text or "Team Strength: Roll to compare teams",
                    font=make_ui_font(12, "bold"),
                    text_color="#B8B8C8" if not self._strength_summary_text else "#79C58F",
                )
                self._strength_summary_label.pack(pady=(0, 4), before=self.btn_frame)
                self._bind_team_scroll(self._strength_summary_label)
        else:
            self.team_options_row.pack_forget()
            if self._team_b_frame is not None:
                self._team_b_names = [entry.get() for entry in self.team_b_player_entries]
                self._team_b_frame.destroy()
                self._team_b_frame = None
                self.team_b_player_entries = []
                self.team_b_result_labels = []
                self.team_b_lock_buttons = []
                self.team_b_reroll_buttons = []
            if self._balance_checkbox is not None:
                self._balance_checkbox.destroy()
                self._balance_checkbox = None
            if self._strength_menu_button is not None:
                self._strength_menu_button.destroy()
                self._strength_menu_button = None
            if self._strength_summary_label is not None:
                self._strength_summary_label.destroy()
                self._strength_summary_label = None
            self.team_a_heading_label.configure(text="Player Names (up to 4)")

        self.team_content_frame.update_idletasks()
        self._update_team_viewport()
        self._update_preset_status("nicknames")

    def setup_team_tab(self, parent):
        """Tab for team setup and randomization with inline results."""
        self._setup_preset_controls(parent, "nicknames")
        container = ctk.CTkFrame(parent)
        container.pack(fill="both", expand=True, padx=6, pady=6)
        self.team_container = container
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        canvas_bg = container._apply_appearance_mode(container.cget("fg_color"))
        team_canvas = tk.Canvas(
            container,
            background=canvas_bg,
            borderwidth=0,
            highlightthickness=0,
        )
        team_canvas.grid(row=0, column=0, sticky="nsew")
        self.team_canvas = team_canvas

        team_scrollbar = ctk.CTkScrollbar(
            container,
            orientation="vertical",
            command=team_canvas.yview,
        )
        team_canvas.configure(yscrollcommand=team_scrollbar.set)
        self.team_scrollbar = team_scrollbar

        content = ctk.CTkFrame(team_canvas, fg_color="transparent")
        self.team_content_frame = content
        self._team_content_window = team_canvas.create_window(
            (0, 0),
            window=content,
            anchor="nw",
        )

        self._team_player_name_width = 200 + 2 * ctk.CTkFont().measure("0")
        self._team_result_font = make_ui_font(13, "bold")
        self._team_result_width = self._team_result_font.measure("0" * 37) + 24

        # Store result labels for updating after randomization
        self.result_labels = []
        players_frame, self.team_a_heading_label = self._build_team_section(
            content,
            "Player Names (up to 4)",
            1,
            self.player_entries,
            self.result_labels,
            "team_a",
            self.team_a_lock_buttons,
            self.team_a_reroll_buttons,
        )
        # Players section
        players_frame.pack(fill="x", pady=(6, 6), padx=6)
        self.team_a_frame = players_frame

        # Seed information and optional Versus controls
        seed_frame = ctk.CTkFrame(content)
        seed_frame.pack(fill="x", pady=(0, 6), padx=6)
        self.seed_frame = seed_frame

        self.team_options_row = ctk.CTkFrame(seed_frame, fg_color="transparent")

        used_seed_row = ctk.CTkFrame(seed_frame, fg_color="transparent")
        used_seed_row.pack(pady=(0, 6))
        self.used_seed_row = used_seed_row
        self.used_seed_label = ctk.CTkLabel(
            used_seed_row,
            text="Used seed: —",
            font=make_ui_font(12),
            text_color="#A8A8B8",
        )
        self.used_seed_label.pack(side="left", padx=(0, 8))

        # Action buttons - centered
        btn_frame = ctk.CTkFrame(content, fg_color="transparent")
        btn_frame.pack(pady=(6, 6))
        self.btn_frame = btn_frame

        self.randomize_button = ctk.CTkButton(
            btn_frame,
            text="Randomize Careers",
            command=self.randomize,
            width=200,
            height=38,
            font=make_ui_font(15, "bold"),
            fg_color="#FFD700",
            hover_color="#FFC000",
            text_color="#333333"
        )
        self.randomize_button.pack(side="left")

        self.copy_results_button = ctk.CTkButton(
            btn_frame,
            text="Copy Results",
            command=self.copy_results,
            width=130,
            height=38,
            font=make_ui_font(14, "bold"),
            fg_color="#2E5A44",
            hover_color="#3B7357",
            state="disabled",
        )
        self.copy_results_button.pack(side="left", padx=(8, 0))

        team_canvas.bind("<Configure>", self._update_team_viewport, add="+")
        content.bind("<Configure>", self._update_team_viewport, add="+")
        self._bind_team_scroll(team_canvas)
        self._bind_team_scroll(content)

    def get_current_weights(self):
        """Read current weights from the UI sliders."""
        weights = {}
        for char_name, entries in self.weight_entries.items():
            char_weight = entries["weight"].get()

            class_weights = {}
            for cls_name, var in entries["classes"].items():
                class_weights[cls_name] = var.get()

            weights[char_name] = {"weight": char_weight, "classes": class_weights}

        return weights

    def get_current_strengths(self):
        """Read current career strength ratings from the UI sliders."""
        return {
            cls_name: var.get()
            for cls_name, var in self.strength_entries.items()
        }

    def _update_used_seed_display(self, seed):
        self._last_used_seed = seed
        if seed is None:
            self.used_seed_label.configure(text="Used seed: —", text_color="#A8A8B8")
        else:
            self.used_seed_label.configure(text=f"Used seed: {seed}", text_color="#D9D9E5")

    def format_results_for_discord(self):
        """Format the most recent randomization results for pasting into Discord."""
        if not self._last_roll_state:
            return ""

        roll = self._last_roll_state
        seed = roll["seed"]
        seed_suffix = f" (Seed: `{seed}`)" if seed is not None else " (Custom reroll)"
        if roll["mode"] != "2 Teams (Versus)":
            lines = [f"**Vermintide 2 - Randomized Careers**{seed_suffix}"]
            for player, char, cls in roll["team_a"]:
                lines.append(f"• **{player}:** {char} — {cls}")
            return "\n".join(lines)

        lines = [f"**Vermintide 2 - Versus Randomized Careers**{seed_suffix}"]
        strengths = roll["strengths"]
        team_sections = (("Team A", roll["team_a"]), ("Team B", roll["team_b"]))
        for team_title, assignments in team_sections:
            if not assignments:
                continue
            power = team_strength(assignments, strengths=strengths)
            avg = power / len(assignments)
            lines.append(f"**{team_title}** (Power: {power}, avg {avg:.1f})")
            for player, char, cls in assignments:
                lines.append(f"• **{player}:** {char} — {cls}")
        if roll["team_a"] and roll["team_b"] and roll["balanced"]:
            lines.append("_Balanced teams enabled_")
        return "\n".join(lines)

    def copy_results(self):
        """Copy formatted randomization results to the system clipboard."""
        formatted = self.format_results_for_discord()
        if not formatted:
            messagebox.showinfo("No results", "Randomize careers first before copying.", parent=self)
            return

        self.clipboard_clear()
        self.clipboard_append(formatted)
        self.update_idletasks()

        if self._copy_feedback_after_id is not None:
            self.after_cancel(self._copy_feedback_after_id)
            self._copy_feedback_after_id = None
        self.copy_results_button.configure(text="Copied!")

        def restore_copy_button():
            self._copy_feedback_after_id = None
            if self.winfo_exists() and self.copy_results_button.winfo_exists():
                self.copy_results_button.configure(text="Copy Results")

        self._copy_feedback_after_id = self.after(1500, restore_copy_button)

    def _team_slot_refs(self, team_key):
        if team_key == "team_a":
            return (
                self.player_entries,
                self.result_labels,
                self.team_a_lock_buttons,
                self.team_a_reroll_buttons,
                self._team_a_names_locked,
                self._team_a_results,
            )
        if team_key == "team_b":
            return (
                self.team_b_player_entries,
                self.team_b_result_labels,
                self.team_b_lock_buttons,
                self.team_b_reroll_buttons,
                self._team_b_locked,
                self._team_b_results,
            )
        raise ValueError(f"Unknown team key: {team_key}")

    def _sync_slot_controls(self, team_key, slot_idx):
        _, _, lock_buttons, reroll_buttons, locked_flags, results = self._team_slot_refs(team_key)
        if slot_idx >= len(lock_buttons) or slot_idx >= len(reroll_buttons):
            return
        is_locked = locked_flags[slot_idx]
        has_result = results[slot_idx] is not None
        if is_locked and not has_result:
            locked_flags[slot_idx] = False
            is_locked = False

        if is_locked:
            lock_buttons[slot_idx].configure(
                text="Locked",
                fg_color="#B58900",
                hover_color="#D4A61A",
                text_color="#FFFFFF",
                state="normal",
            )
            reroll_buttons[slot_idx].configure(state="disabled")
        else:
            lock_buttons[slot_idx].configure(
                text="Lock",
                fg_color="#35354d",
                hover_color="#464664",
                text_color="#D9D9E5",
                state="normal" if has_result else "disabled",
            )
            reroll_buttons[slot_idx].configure(state="normal")

    def toggle_slot_lock(self, team_key, slot_idx):
        """Toggle lock state for a single player slot."""
        _, _, _, _, locked_flags, results = self._team_slot_refs(team_key)
        if not locked_flags[slot_idx] and results[slot_idx] is None:
            return
        locked_flags[slot_idx] = not locked_flags[slot_idx]
        self._sync_slot_controls(team_key, slot_idx)

    def _collect_team_assignments(self, team_key):
        entries, _, _, _, _, results = self._team_slot_refs(team_key)
        assignments = []
        for idx, entry in enumerate(entries):
            name = entry.get().strip()
            assigned = results[idx]
            if name and assigned is not None:
                assignments.append((name, assigned[0], assigned[1]))
        return assignments

    def _update_versus_strength_summary(self, team_a_result, team_b_result, strengths, balanced):
        if self._strength_summary_label is None:
            return
        power_a = team_strength(team_a_result, strengths=strengths)
        power_b = team_strength(team_b_result, strengths=strengths)
        avg_a = power_a / len(team_a_result) if team_a_result else 0.0
        avg_b = power_b / len(team_b_result) if team_b_result else 0.0
        summary_text = (
            f"Team A Power: {power_a} (avg {avg_a:.1f})   |   "
            f"Team B Power: {power_b} (avg {avg_b:.1f})"
        )
        if team_a_result and team_b_result and balanced:
            summary_text += "   •   Balanced"
        self._strength_summary_text = summary_text
        self._strength_summary_label.configure(
            text=summary_text,
            text_color="#79C58F" if abs(avg_a - avg_b) <= 0.5 else "#FFD700",
        )

    @staticmethod
    def _pick_single_slot_career(
        player_name,
        weights,
        excluded_characters,
        avoid_assignment=None,
        rng=None,
    ):
        rng = rng if rng is not None else random.Random()
        candidates = active_character_pool(weights, excluded_characters)
        if not candidates:
            raise ValueError(
                "No active characters with positive weight and at least one active career remain."
            )

        if avoid_assignment is not None:
            prev_char, prev_cls = avoid_assignment
            filtered = deepcopy(candidates)
            if prev_char in filtered:
                filtered[prev_char]["classes"].pop(prev_cls, None)
                if not filtered[prev_char]["classes"]:
                    del filtered[prev_char]
            if filtered:
                candidates = filtered

        char_weights = {name: data["weight"] for name, data in candidates.items()}
        selected_char = weighted_choice(char_weights, rng=rng)
        class_weights = candidates[selected_char]["classes"]
        selected_class = weighted_choice(class_weights, rng=rng)
        return player_name, selected_char, selected_class

    def reroll_slot(self, team_key, slot_idx):
        """Reroll only one unlocked player slot while excluding teammates' characters."""
        entries, result_labels, _, _, locked_flags, results = self._team_slot_refs(team_key)
        if locked_flags[slot_idx]:
            return

        player_name = entries[slot_idx].get().strip()
        if not player_name:
            messagebox.showwarning(
                "Warning",
                "Please enter a player name for this slot before rerolling.",
                parent=self,
            )
            return

        excluded_characters = {
            results[other_idx][0]
            for other_idx, entry in enumerate(entries)
            if other_idx != slot_idx
            and entry.get().strip()
            and results[other_idx] is not None
        }
        current_weights = self.get_current_weights()
        current_strengths = self.get_current_strengths()
        try:
            _, new_char, new_cls = self._pick_single_slot_career(
                player_name,
                current_weights,
                excluded_characters,
                avoid_assignment=results[slot_idx],
            )
        except ValueError:
            messagebox.showwarning(
                "No active characters",
                "No remaining active characters with weight > 0 and an active career (> 0) are available for this slot.",
                parent=self,
            )
            return

        results[slot_idx] = (new_char, new_cls)
        self._set_result_label(
            result_labels[slot_idx],
            f"{new_char} - {new_cls}",
            "#FFD700",
            icon=self._get_career_icon(new_char, new_cls),
        )
        self._sync_slot_controls(team_key, slot_idx)

        team_a_result = self._collect_team_assignments("team_a")
        team_b_result = self._collect_team_assignments("team_b") if self._is_versus_mode() else []
        self._last_roll_state = {
            "mode": self.team_mode_var.get(),
            "seed": None,
            "team_a": team_a_result,
            "team_b": team_b_result,
            "balanced": self._is_versus_mode() and self.balance_strength_var.get(),
            "strengths": current_strengths,
        }
        self._update_used_seed_display(None)
        if self._is_versus_mode():
            self._update_versus_strength_summary(
                team_a_result,
                team_b_result,
                current_strengths,
                self.balance_strength_var.get(),
            )
        self.copy_results_button.configure(state="normal")

    def randomize(self):
        """Perform the randomization and display results inline."""
        team_a_players = []
        for i, entry in enumerate(self.player_entries):
            name = entry.get().strip()
            if name:
                team_a_players.append((i, name))

        team_b_players = []
        if self._is_versus_mode():
            for i, entry in enumerate(self.team_b_player_entries):
                name = entry.get().strip()
                if name:
                    team_b_players.append((i, name))

        if not team_a_players and not team_b_players:
            messagebox.showwarning("Warning", "Please enter at least one player name.")
            return

        effective_seed = random.SystemRandom().randint(10, 9999999)

        # Get current weights and career strengths from UI and validate active character count
        current_weights = self.get_current_weights()
        current_strengths = self.get_current_strengths()

        planned_a_locked = {
            idx: self._team_a_results[idx]
            for idx, entry in enumerate(self.player_entries)
            if entry.get().strip()
            and self._team_a_names_locked[idx]
            and self._team_a_results[idx] is not None
        }
        planned_a_unlocked_count = len(team_a_players) - len(planned_a_locked)
        available_a_count = len(
            active_character_pool(
                current_weights,
                {char for char, _cls in planned_a_locked.values()},
            )
        )
        if available_a_count < planned_a_unlocked_count:
            team_label = "Team A" if self._is_versus_mode() else "the team"
            messagebox.showwarning(
                "Not enough active characters",
                f"Not enough active characters for {team_label}: "
                f"{planned_a_unlocked_count} unlocked player(s) need a character, "
                f"but only {available_a_count} active character(s) have weight > 0 "
                f"and at least one career with weight > 0.\n\n"
                "Increase weights in Character Weights or reduce the number of players.",
                parent=self,
            )
            return

        if self._is_versus_mode():
            planned_b_locked = {
                idx: self._team_b_results[idx]
                for idx, entry in enumerate(self.team_b_player_entries)
                if entry.get().strip()
                and self._team_b_locked[idx]
                and self._team_b_results[idx] is not None
            }
            planned_b_unlocked_count = len(team_b_players) - len(planned_b_locked)
            available_b_count = len(
                active_character_pool(
                    current_weights,
                    {char for char, _cls in planned_b_locked.values()},
                )
            )
            if available_b_count < planned_b_unlocked_count:
                messagebox.showwarning(
                    "Not enough active characters",
                    f"Not enough active characters for Team B: "
                    f"{planned_b_unlocked_count} unlocked player(s) need a character, "
                    f"but only {available_b_count} active character(s) have weight > 0 "
                    f"and at least one career with weight > 0.\n\n"
                    "Increase weights in Character Weights or reduce the number of players.",
                    parent=self,
                )
                return

        # Clear empty or unlocked slots while keeping locked slots intact
        team_a_locked = {}
        team_a_unlocked = []
        for idx, entry in enumerate(self.player_entries):
            name = entry.get().strip()
            if not name:
                self._team_a_names_locked[idx] = False
                self._team_a_results[idx] = None
                self._set_result_label(self.result_labels[idx], "—", "#8A8A9B")
                self._sync_slot_controls("team_a", idx)
            elif self._team_a_names_locked[idx] and self._team_a_results[idx] is not None:
                team_a_locked[idx] = self._team_a_results[idx]
            else:
                self._team_a_names_locked[idx] = False
                self._team_a_results[idx] = None
                self._set_result_label(self.result_labels[idx], "—", "#8A8A9B")
                self._sync_slot_controls("team_a", idx)
                team_a_unlocked.append((idx, name))

        team_b_locked = {}
        team_b_unlocked = []
        if self._is_versus_mode():
            for idx, entry in enumerate(self.team_b_player_entries):
                name = entry.get().strip()
                if not name:
                    self._team_b_locked[idx] = False
                    self._team_b_results[idx] = None
                    self._set_result_label(self.team_b_result_labels[idx], "—", "#8A8A9B")
                    self._sync_slot_controls("team_b", idx)
                elif self._team_b_locked[idx] and self._team_b_results[idx] is not None:
                    team_b_locked[idx] = self._team_b_results[idx]
                else:
                    self._team_b_locked[idx] = False
                    self._team_b_results[idx] = None
                    self._set_result_label(self.team_b_result_labels[idx], "—", "#8A8A9B")
                    self._sync_slot_controls("team_b", idx)
                    team_b_unlocked.append((idx, name))

        if not self._is_versus_mode():
            excluded_a = {char for char, _cls in team_a_locked.values()}
            if team_a_unlocked:
                if excluded_a:
                    rolled_a = self.perform_randomization(
                        [p[1] for p in team_a_unlocked],
                        effective_seed,
                        current_weights,
                        excluded_characters=excluded_a,
                    )
                else:
                    rolled_a = self.perform_randomization(
                        [p[1] for p in team_a_unlocked],
                        effective_seed,
                        current_weights,
                    )
            else:
                rolled_a = []

            for (idx, _name), (_, char, cls) in zip(team_a_unlocked, rolled_a):
                self._team_a_results[idx] = (char, cls)
                self._set_result_label(
                    self.result_labels[idx],
                    f"{char} - {cls}",
                    "#FFD700",
                    icon=self._get_career_icon(char, cls),
                )
                self._sync_slot_controls("team_a", idx)

            full_result = []
            unlocked_iter = iter(rolled_a)
            for idx, name in team_a_players:
                if idx in team_a_locked:
                    char, cls = team_a_locked[idx]
                    full_result.append((name, char, cls))
                else:
                    item = next(unlocked_iter, None)
                    if item is not None:
                        full_result.append(item)

            self._last_roll_state = {
                "mode": "1 Team",
                "seed": effective_seed,
                "team_a": full_result,
                "team_b": [],
                "balanced": False,
                "strengths": current_strengths,
            }
            self._update_used_seed_display(effective_seed)
            self.copy_results_button.configure(state="normal")
            return

        rolled_a, rolled_b = self.perform_versus_randomization(
            [p[1] for p in team_a_unlocked],
            [p[1] for p in team_b_unlocked],
            seed=effective_seed,
            weights=current_weights,
            balance_strength=self.balance_strength_var.get(),
            strengths=current_strengths,
            team_a_locked=[
                (name, *team_a_locked[idx])
                for idx, name in team_a_players
                if idx in team_a_locked
            ],
            team_b_locked=[
                (name, *team_b_locked[idx])
                for idx, name in team_b_players
                if idx in team_b_locked
            ],
        )
        for (idx, _name), (_, char, cls) in zip(team_a_unlocked, rolled_a):
            self._team_a_results[idx] = (char, cls)
            self._set_result_label(
                self.result_labels[idx],
                f"{char} - {cls}",
                "#FFD700",
                icon=self._get_career_icon(char, cls),
            )
            self._sync_slot_controls("team_a", idx)
        for (idx, _name), (_, char, cls) in zip(team_b_unlocked, rolled_b):
            self._team_b_results[idx] = (char, cls)
            self._set_result_label(
                self.team_b_result_labels[idx],
                f"{char} - {cls}",
                "#FFD700",
                icon=self._get_career_icon(char, cls),
            )
            self._sync_slot_controls("team_b", idx)

        team_a_result = []
        unlocked_a_iter = iter(rolled_a)
        for idx, name in team_a_players:
            if idx in team_a_locked:
                team_a_result.append((name, *team_a_locked[idx]))
            else:
                item = next(unlocked_a_iter, None)
                if item is not None:
                    team_a_result.append(item)

        team_b_result = []
        unlocked_b_iter = iter(rolled_b)
        for idx, name in team_b_players:
            if idx in team_b_locked:
                team_b_result.append((name, *team_b_locked[idx]))
            else:
                item = next(unlocked_b_iter, None)
                if item is not None:
                    team_b_result.append(item)

        self._update_versus_strength_summary(
            team_a_result,
            team_b_result,
            current_strengths,
            self.balance_strength_var.get(),
        )

        self._last_roll_state = {
            "mode": "2 Teams (Versus)",
            "seed": effective_seed,
            "team_a": team_a_result,
            "team_b": team_b_result,
            "balanced": self.balance_strength_var.get(),
            "strengths": current_strengths,
        }
        self._update_used_seed_display(effective_seed)
        self.copy_results_button.configure(state="normal")

    def perform_versus_randomization(
        self,
        team_a_players,
        team_b_players,
        seed=None,
        weights=None,
        balance_strength=True,
        attempts=48,
        strengths=None,
        team_a_locked=None,
        team_b_locked=None,
    ):
        """Randomize two independent teams, optionally minimizing average strength imbalance."""
        rng = random.Random(seed) if seed is not None else random.Random()
        team_a_locked = list(team_a_locked or ())
        team_b_locked = list(team_b_locked or ())
        excluded_a = {char for _, char, _ in team_a_locked}
        excluded_b = {char for _, char, _ in team_b_locked}

        if not balance_strength or (
            not team_a_players and not team_b_players
        ) or (
            not (team_a_players or team_a_locked) or not (team_b_players or team_b_locked)
        ):
            return (
                self.perform_randomization(
                    team_a_players,
                    weights=weights,
                    rng=rng,
                    excluded_characters=excluded_a,
                ),
                self.perform_randomization(
                    team_b_players,
                    weights=weights,
                    rng=rng,
                    excluded_characters=excluded_b,
                ),
            )

        best_pair = None
        best_score = None
        for _ in range(max(1, attempts)):
            cand_a = self.perform_randomization(
                team_a_players,
                weights=weights,
                rng=rng,
                excluded_characters=excluded_a,
            )
            cand_b = self.perform_randomization(
                team_b_players,
                weights=weights,
                rng=rng,
                excluded_characters=excluded_b,
            )
            combined_a = team_a_locked + cand_a
            combined_b = team_b_locked + cand_b
            strength_a = team_strength(combined_a, strengths=strengths)
            strength_b = team_strength(combined_b, strengths=strengths)
            avg_diff = abs(strength_a / len(combined_a) - strength_b / len(combined_b))
            total_diff = abs(strength_a - strength_b)
            score = (round(avg_diff, 6), total_diff)
            if best_score is None or score < best_score:
                best_score = score
                best_pair = (cand_a, cand_b)
                if score == (0.0, 0):
                    break
        return best_pair

    def perform_randomization(
        self,
        players,
        seed=None,
        weights=None,
        rng=None,
        excluded_characters=None,
    ):
        """Core randomization logic."""
        if rng is None:
            rng = random.Random(seed) if seed is not None else random.Random()

        available = active_character_pool(weights, excluded_characters)
        if len(available) < len(players):
            raise ValueError(
                f"Not enough active characters ({len(available)}) for {len(players)} player(s)."
            )

        results = []
        for player in players:
            # Select character based on positive weights
            char_weights = {name: data["weight"] for name, data in available.items()}
            selected_char = weighted_choice(char_weights, rng=rng)

            # Select class based on positive weights
            class_weights = available[selected_char]["classes"]
            selected_class = weighted_choice(class_weights, rng=rng)

            results.append((player, selected_char, selected_class))

            # Remove character from available pool
            del available[selected_char]

        return results


if __name__ == "__main__":
    app = VersusRandomizerApp()
    app.mainloop()
