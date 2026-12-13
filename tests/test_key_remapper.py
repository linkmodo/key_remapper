"""
Tests for the key remapper engine.

These drive ``_handle_key_event`` directly instead of installing a real hook, so
the whole rule engine - remaps, blocks, dual-role keys, per-app profiles, the
pause hotkey and the Copilot key - is testable without touching the keyboard.

Run with:  python -m unittest discover -s tests
"""

import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Keep every test run away from the real %APPDATA%\KeyRemapper: the module
# opens its log there the moment it is imported. (Microsoft Store Python would
# otherwise write into its private, virtualised copy of AppData - which is how
# this went unnoticed for a while.)
TEST_HOME = tempfile.mkdtemp(prefix="keyremapper-tests-")
os.environ['APPDATA'] = TEST_HOME
os.environ['LOCALAPPDATA'] = TEST_HOME

import key_remapper as kr  # noqa: E402


LSHIFT = int(kr.VirtualKey.VK_LSHIFT)
LCTRL = int(kr.VirtualKey.VK_LCONTROL)
LWIN = int(kr.VirtualKey.VK_LWIN)
F13 = int(kr.VirtualKey.VK_F13)
F23 = int(kr.VirtualKey.VK_F23)
CAPS = int(kr.VirtualKey.VK_CAPITAL)
ESC = int(kr.VirtualKey.VK_ESCAPE)
APPS = int(kr.VirtualKey.VK_APPS)
RALT = int(kr.VirtualKey.VK_RMENU)
LALT = int(kr.VirtualKey.VK_LMENU)
KEY_A = 0x41
KEY_J = 0x4A


class FakeRemapper(kr.KeyRemapper):
    """A remapper that records injected keys and actions instead of running them."""

    def __init__(self):
        super().__init__()
        self.sent = []
        self.actions = []
        self.typed = []
        self.clock = 1000.0

    def _send_key(self, vk_code, key_up=False):
        self.sent.append((vk_code, 'up' if key_up else 'down'))

    def _queue_action(self, action, value):
        self.actions.append((action, value))

    def _send_text(self, text):
        self.typed.append(text)

    def now(self):
        return self.clock

    def down(self, vk, scan=0):
        return self._handle_key_event(vk, True, False, scan)

    def up(self, vk, scan=0):
        return self._handle_key_event(vk, False, True, scan)

    def tap(self, vk):
        return self.down(vk), self.up(vk)


class MonotonicPatch:
    """Freeze/advance time.monotonic inside the module under test."""

    def __init__(self, remapper):
        self.remapper = remapper
        self.original = None

    def __enter__(self):
        self.original = kr.time.monotonic
        kr.time.monotonic = self.remapper.now
        return self

    def __exit__(self, *exc):
        kr.time.monotonic = self.original


class ParsingTests(unittest.TestCase):

    def setUp(self):
        self.remapper = FakeRemapper()

    def test_parses_combination_with_modifiers_first(self):
        self.assertEqual(
            self.remapper.parse_key_string('a+ctrl'),
            (int(kr.VirtualKey.VK_CONTROL), KEY_A)
        )

    def test_unknown_key_raises(self):
        with self.assertRaises(ValueError):
            self.remapper.parse_key_string('notakey')

    def test_signature_groups_modifiers_by_family(self):
        generic = kr.combo_signature((int(kr.VirtualKey.VK_SHIFT), F23))
        specific = kr.combo_signature((LSHIFT, F23))
        self.assertEqual(generic, specific)

    def test_signature_of_modifier_only_combo(self):
        families, main = kr.combo_signature((int(kr.VirtualKey.VK_CONTROL), LSHIFT))
        self.assertEqual(families, frozenset({'ctrl'}))
        self.assertEqual(main, LSHIFT)

    def test_empty_combination_rejected(self):
        with self.assertRaises(ValueError):
            kr.combo_signature(())


class RemapTests(unittest.TestCase):

    def setUp(self):
        self.remapper = FakeRemapper()

    def test_single_key_remap_suppresses_and_injects(self):
        self.remapper.add_mapping('f13', 'a')

        self.assertTrue(self.remapper.down(F13))
        self.assertEqual(self.remapper.sent, [(KEY_A, 'down')])

        self.assertTrue(self.remapper.up(F13))
        self.assertEqual(self.remapper.sent[-1], (KEY_A, 'up'))

    def test_combination_matches_side_specific_modifiers(self):
        """The hook reports VK_LCONTROL; the user typed the generic 'ctrl'."""
        self.remapper.add_mapping('ctrl+shift+a', 'f13')

        self.assertFalse(self.remapper.down(LCTRL))
        self.assertFalse(self.remapper.down(LSHIFT))
        self.assertTrue(self.remapper.down(KEY_A))
        self.assertEqual(self.remapper.sent, [(F13, 'down')])

    def test_unmapped_key_passes_through(self):
        self.remapper.add_mapping('f13', 'a')
        self.assertFalse(self.remapper.down(KEY_J))
        self.assertEqual(self.remapper.sent, [])

    def test_blocked_key_is_swallowed_both_ways(self):
        self.remapper.block_key('f13')
        self.assertTrue(self.remapper.down(F13))
        self.assertTrue(self.remapper.up(F13))
        self.assertEqual(self.remapper.sent, [])

    def test_disabled_mapping_is_ignored(self):
        self.remapper.add_mapping('f13', 'a')
        self.remapper.toggle_mapping('f13')
        self.assertFalse(self.remapper.down(F13))
        self.assertEqual(self.remapper.sent, [])

    def test_mouse_button_source_is_recognised(self):
        self.remapper.add_mapping('mouse4', 'a')
        self.assertTrue(self.remapper._needs_mouse_hook)
        self.assertTrue(self.remapper.down(int(kr.VirtualKey.VK_XBUTTON1)))
        self.assertEqual(self.remapper.sent, [(KEY_A, 'down')])

    def test_mouse_hook_not_needed_without_mouse_rules(self):
        self.remapper.add_mapping('f13', 'a')
        self.assertFalse(self.remapper._needs_mouse_hook)


class MouseHookTests(unittest.TestCase):
    """Drives _mouse_callback with fabricated hook structures."""

    def setUp(self):
        self.remapper = FakeRemapper()

    def _event(self, message, x_button=0):
        struct = kr.MSLLHOOKSTRUCT()
        struct.mouseData = x_button << 16
        struct.flags = 0
        struct.dwExtraInfo = 0
        return self.remapper._mouse_callback(0, message, kr.ctypes.pointer(struct))

    def test_side_button_is_remapped(self):
        self.remapper.add_mapping('mouse4', 'a')
        self.assertEqual(self._event(kr.WM_XBUTTONDOWN, kr.XBUTTON1), 1)
        self.assertEqual(self.remapper.sent, [(KEY_A, 'down')])

        self.assertEqual(self._event(kr.WM_XBUTTONUP, kr.XBUTTON1), 1)
        self.assertEqual(self.remapper.sent[-1], (KEY_A, 'up'))

    def test_second_side_button_is_distinct(self):
        self.remapper.add_mapping('mouse4', 'a')
        self.assertNotEqual(self._event(kr.WM_XBUTTONDOWN, kr.XBUTTON2), 1)
        self.assertEqual(self.remapper.sent, [])

    def test_middle_button_can_be_blocked(self):
        self.remapper.block_key('mouse3')
        self.assertEqual(self._event(kr.WM_MBUTTONDOWN), 1)
        self.assertEqual(self._event(kr.WM_MBUTTONUP), 1)

    def test_mouse_movement_is_ignored_cheaply(self):
        self.remapper.add_mapping('mouse4', 'a')
        self.assertNotEqual(self._event(kr.WM_MOUSEMOVE), 1)
        self.assertEqual(self.remapper.sent, [])

    def test_our_own_injected_clicks_are_skipped(self):
        self.remapper.block_key('mouse3')
        struct = kr.MSLLHOOKSTRUCT()
        struct.flags = kr.LLKHF_INJECTED
        struct.dwExtraInfo = self.remapper._injection_marker
        result = self.remapper._mouse_callback(0, kr.WM_MBUTTONDOWN, kr.ctypes.pointer(struct))
        self.assertNotEqual(result, 1)

    def test_mouse_buttons_may_be_sent(self):
        """Since v2.7 a rule can press a button as well as be triggered by one."""
        self.assertTrue(self.remapper.add_mapping('f13', 'mouse4'))
        self.assertTrue(self.remapper.add_mapping('f14', 'a', hold='mouse5'))

    def test_mouse_source_combines_with_keyboard_modifiers(self):
        self.remapper.add_mapping('ctrl+mouse4', 'a')
        self.remapper.down(LCTRL)
        self.assertEqual(self._event(kr.WM_XBUTTONDOWN, kr.XBUTTON1), 1)
        self.assertEqual(self.remapper.sent, [(KEY_A, 'down')])


class ConflictTests(unittest.TestCase):

    def setUp(self):
        self.remapper = FakeRemapper()

    def test_duplicate_source_is_reported(self):
        self.remapper.add_mapping('f13', 'a')
        self.assertIn('already remapped', self.remapper.find_conflict('f13'))

    def test_blocked_key_conflicts_with_new_mapping(self):
        self.remapper.block_key('ctrl+f13')
        self.assertIn('already blocked', self.remapper.find_conflict('ctrl+f13'))

    def test_same_key_in_different_apps_does_not_conflict(self):
        self.remapper.add_mapping('f13', 'a', app='game.exe')
        self.assertIsNone(self.remapper.find_conflict('f13'))
        self.assertIsNone(self.remapper.find_conflict('f13', app='other.exe'))

    def test_editing_a_rule_does_not_conflict_with_itself(self):
        self.remapper.add_mapping('f13', 'a')
        keys = self.remapper.parse_key_string('f13')
        self.assertIsNone(self.remapper.find_conflict('f13', ignore=(keys, '')))


class PerAppTests(unittest.TestCase):

    def setUp(self):
        self.remapper = FakeRemapper()
        self.foreground = ''
        self.remapper._foreground_exe = lambda: self.foreground

    def test_rule_only_applies_in_its_app(self):
        self.remapper.add_mapping('f13', 'a', app='game.exe')

        self.foreground = 'notepad.exe'
        self.assertFalse(self.remapper.down(F13))
        self.assertEqual(self.remapper.sent, [])

        self.foreground = 'game.exe'
        self.assertTrue(self.remapper.down(F13))
        self.assertEqual(self.remapper.sent, [(KEY_A, 'down')])

    def test_app_rule_wins_over_global_rule(self):
        self.remapper.add_mapping('f13', 'a')
        self.remapper.add_mapping('f13', 'j', app='game.exe')

        self.foreground = 'game.exe'
        self.remapper.down(F13)
        self.assertEqual(self.remapper.sent, [(KEY_J, 'down')])

    def test_global_rule_still_applies_in_other_apps(self):
        self.remapper.add_mapping('f13', 'a')
        self.remapper.add_mapping('f13', 'j', app='game.exe')

        self.foreground = 'notepad.exe'
        self.remapper.down(F13)
        self.assertEqual(self.remapper.sent, [(KEY_A, 'down')])

    def test_app_names_are_normalised(self):
        self.remapper.add_mapping('f13', 'a', app=r'C:\Games\Game.EXE')
        self.foreground = 'game.exe'
        self.assertTrue(self.remapper.down(F13))

    def test_foreground_lookup_skipped_without_app_rules(self):
        remapper = FakeRemapper()
        remapper.add_mapping('f13', 'a')
        self.assertEqual(remapper._foreground_exe(), '')


class SharedAppRuleTests(unittest.TestCase):
    """One rule scoped to several apps: "blender.exe, krita.exe"."""

    def setUp(self):
        self.remapper = FakeRemapper()
        self.foreground = ''
        self.remapper._foreground_exe = lambda: self.foreground

    def fires_in(self, app, vk=F13):
        self.foreground = app
        self.remapper.sent.clear()
        swallowed = self.remapper.down(vk)
        self.remapper.up(vk)
        return self.remapper.sent[0][0] if swallowed and self.remapper.sent else None

    def test_apps_are_normalised_sorted_and_deduplicated(self):
        normalize = kr.KeyRemapper.normalize_app
        self.assertEqual(normalize(r'Krita.EXE, "C:\Program Files\Blender\blender.exe"; krita.exe'),
                         'blender.exe, krita.exe')
        self.assertEqual(normalize('game.exe'), 'game.exe', "one app is stored as it always was")
        self.assertEqual(normalize(r'C:\Games\Game.EXE'), 'game.exe')
        self.assertEqual(normalize(' , ;'), '')

    def test_rule_fires_in_each_of_its_apps_only(self):
        self.remapper.add_mapping('f13', 'a', app='blender.exe, krita.exe')
        self.assertEqual(self.fires_in('blender.exe'), KEY_A)
        self.assertEqual(self.fires_in('krita.exe'), KEY_A)
        self.assertIsNone(self.fires_in('notepad.exe'))

    def test_shared_rule_beats_a_global_one_in_its_apps(self):
        self.remapper.add_mapping('f13', 'j')
        self.remapper.add_mapping('f13', 'a', app='blender.exe, krita.exe')
        self.assertEqual(self.fires_in('krita.exe'), KEY_A)
        self.assertEqual(self.fires_in('notepad.exe'), KEY_J)

    def test_app_order_does_not_matter_for_remove_and_toggle(self):
        self.remapper.add_mapping('f13', 'a', app='blender.exe, krita.exe')
        self.assertTrue(self.remapper.toggle_mapping('f13', 'Krita.exe,Blender.exe'))
        self.assertFalse(self.remapper.list_mappings()[0]['enabled'])
        self.assertTrue(self.remapper.remove_mapping('f13', 'krita.exe, blender.exe'))
        self.assertEqual(self.remapper.list_mappings(), [])

    def test_overlap_is_reported_as_a_conflict(self):
        self.remapper.add_mapping('f13', 'a', app='blender.exe, krita.exe')
        conflict = self.remapper.find_conflict('f13', 'krita.exe, gimp.exe')
        self.assertIn('in krita.exe', conflict)
        self.assertNotIn('blender', conflict)
        self.assertIsNone(self.remapper.find_conflict('f13', 'gimp.exe'))
        self.assertIsNone(self.remapper.find_conflict('f13'), "a global rule does not clash")

    def test_new_rule_takes_over_the_apps_it_names(self):
        """Replacing F1 in blender.exe leaves the old rule working in krita.exe."""
        self.remapper.add_mapping('f13', 'a', app='blender.exe, krita.exe')
        self.remapper.add_mapping('f13', 'j', app='blender.exe')
        self.assertEqual(self.fires_in('blender.exe'), KEY_J)
        self.assertEqual(self.fires_in('krita.exe'), KEY_A)
        self.assertEqual(sorted(m['app'] for m in self.remapper.list_mappings()),
                         ['blender.exe', 'krita.exe'])

    def test_a_rule_left_with_no_apps_is_removed(self):
        self.remapper.add_mapping('f13', 'a', app='krita.exe')
        self.remapper.add_mapping('f13', 'j', app='blender.exe, krita.exe')
        self.assertEqual([m['app'] for m in self.remapper.list_mappings()],
                         ['blender.exe, krita.exe'])

    def test_other_keys_are_never_taken_over(self):
        self.remapper.add_mapping('f14', 'a', app='blender.exe, krita.exe')
        self.remapper.add_mapping('f13', 'j', app='blender.exe')
        self.assertEqual(len(self.remapper.list_mappings()), 2)

    def test_blocks_can_be_shared_too(self):
        self.remapper.block_key('f13', app='blender.exe, krita.exe')
        self.foreground = 'krita.exe'
        self.assertTrue(self.remapper.down(F13))
        self.foreground = 'notepad.exe'
        self.assertFalse(self.remapper.down(F13))


class HeldModifierTests(unittest.TestCase):
    """Modifiers the user holds stay held, whatever a rule sends meanwhile."""

    SHIFT, CTRL = int(kr.VirtualKey.VK_SHIFT), int(kr.VirtualKey.VK_CONTROL)
    RCTRL = int(kr.VirtualKey.VK_RCONTROL)

    def setUp(self):
        self.remapper = FakeRemapper()

    def test_a_combination_target_stays_down_together_while_held(self):
        self.remapper.add_mapping('f13', 'ctrl+shift+z')
        self.remapper.down(F13)
        self.assertEqual(self.remapper.sent, [(self.SHIFT, 'down'), (self.CTRL, 'down'),
                                              (0x5A, 'down')])
        self.remapper.up(F13)
        self.assertEqual(self.remapper.sent[3:], [(0x5A, 'up'), (self.CTRL, 'up'),
                                                  (self.SHIFT, 'up')])

    def test_releasing_a_rule_does_not_release_modifiers_still_held(self):
        """Holding Ctrl+Shift, tapping the trigger: Ctrl+Shift must stay down."""
        self.remapper.add_mapping('ctrl+shift+f13', 'ctrl+shift+z')
        self.remapper.down(LCTRL)
        self.remapper.down(LSHIFT)
        self.remapper.down(F13)
        self.remapper.sent.clear()
        self.remapper.up(F13)
        self.assertEqual(self.remapper.sent, [(0x5A, 'up')])

    def test_modifiers_let_go_of_meanwhile_are_released(self):
        self.remapper.add_mapping('ctrl+f13', 'ctrl+shift+z')
        self.remapper.down(LCTRL)
        self.remapper.down(F13)
        self.remapper.sent.clear()
        self.remapper.up(F13)
        self.assertEqual(self.remapper.sent, [(0x5A, 'up'), (self.SHIFT, 'up')])

    def test_the_other_side_does_not_keep_a_sent_modifier_down(self):
        """A held Right Ctrl must not leave the rule's (left) Ctrl stuck."""
        self.remapper.add_mapping('ctrl+f13', 'ctrl+z')
        self.remapper.down(self.RCTRL)
        self.remapper.down(F13)
        self.remapper.sent.clear()
        self.remapper.up(F13)
        self.assertEqual(self.remapper.sent, [(0x5A, 'up'), (self.CTRL, 'up')])


class KeyDelayTests(unittest.TestCase):
    """Settings → delay between sent keys, for programs like Blender."""

    def setUp(self):
        self.remapper = FakeRemapper()
        self.sleeps = []
        self.remapper._sleep = lambda seconds: self.sleeps.append(
            (seconds, threading.current_thread().name))

    def set_delay(self, ms):
        self.remapper.apply_settings(kr.Settings(key_delay_ms=ms))

    def test_no_delay_sends_at_once_as_before(self):
        self.remapper.add_mapping('f13', 'ctrl+a')
        self.remapper.down(F13)
        self.assertEqual(self.remapper.sent, [(int(kr.VirtualKey.VK_CONTROL), 'down'), (KEY_A, 'down')])
        self.assertIsNone(self.remapper._send_thread, "no sender thread without a delay")

    def test_delay_spaces_out_the_keys_in_order(self):
        self.set_delay(20)
        ctrl = int(kr.VirtualKey.VK_CONTROL)
        self.remapper.add_mapping('f13', 'ctrl+a')
        self.assertTrue(self.remapper.down(F13))
        self.assertTrue(self.remapper.up(F13))
        self.remapper.wait_for_sent_keys()
        self.assertEqual(self.remapper.sent, [(ctrl, 'down'), (KEY_A, 'down'),
                                              (KEY_A, 'up'), (ctrl, 'up')])
        self.assertEqual([s for s, _ in self.sleeps], [0.02] * 4)

    def test_the_hook_itself_never_sleeps(self):
        self.set_delay(20)
        self.remapper.add_mapping('f13', 'ctrl+a')
        self.remapper.down(F13)
        self.remapper.wait_for_sent_keys()
        self.assertTrue(self.sleeps)
        self.assertEqual({name for _, name in self.sleeps}, {"KeyRemapperSender"})

    def test_turning_the_delay_off_mid_burst_keeps_the_order(self):
        """A release must never overtake its own press, whatever the setting does."""
        gate = threading.Event()
        self.remapper._sleep = lambda seconds: gate.wait(2)
        self.set_delay(50)
        self.remapper.add_mapping('f13', 'ctrl+a')
        self.remapper.down(F13)          # queued; the sender is held at the gate
        self.set_delay(0)
        self.remapper.up(F13)            # must queue behind, not jump ahead
        gate.set()
        self.remapper.wait_for_sent_keys()
        ctrl = int(kr.VirtualKey.VK_CONTROL)
        self.assertEqual(self.remapper.sent, [(ctrl, 'down'), (KEY_A, 'down'),
                                              (KEY_A, 'up'), (ctrl, 'up')])

    def test_typed_text_goes_one_character_at_a_time(self):
        self.set_delay(10)
        self.remapper.add_mapping('f13', '', action='text', value='xy')
        self.remapper.down(F13)
        self.remapper.wait_for_sent_keys()
        self.assertEqual(self.remapper.typed, ['x', 'y'])
        self.assertEqual(len(self.sleeps), 2)

    def test_typed_text_without_delay_is_one_burst(self):
        self.remapper.add_mapping('f13', '', action='text', value='xy')
        self.remapper.down(F13)
        self.assertEqual(self.remapper.typed, ['xy'])

    def test_saved_delay_is_kept_in_range(self):
        self.assertEqual(kr.settings_from_dict({"key_delay_ms": 30}).key_delay_ms, 30)
        self.assertEqual(kr.settings_from_dict({"key_delay_ms": 5000}).key_delay_ms,
                         kr.KEY_DELAY_MAX_MS)
        self.assertEqual(kr.settings_from_dict({"key_delay_ms": -4}).key_delay_ms, 0)
        self.assertEqual(kr.settings_from_dict({"key_delay_ms": "x"}).key_delay_ms, 0)
        self.assertEqual(kr.settings_from_dict({}).key_delay_ms, 0, "old configs: no delay")


class DetectDialogModifierTests(unittest.TestCase):
    """The Detect dialog's fallback reads modifiers from tkinter's event state."""

    @classmethod
    def setUpClass(cls):
        import key_remapper_gui
        cls.gui = key_remapper_gui

    def test_numlock_is_not_alt(self):
        """Tk sets 0x0008 for NumLock on Windows - measured, not assumed."""
        self.assertEqual(self.gui.tk_modifiers(0x0008), [])

    def test_real_modifiers_are_read(self):
        self.assertEqual(self.gui.tk_modifiers(0x20000), ['alt'])
        self.assertEqual(self.gui.tk_modifiers(0x0001 | 0x0004 | 0x0008), ['ctrl', 'shift'])

    def test_app_list_fits_the_column(self):
        self.assertEqual(self.gui.apps_label(''), 'all')
        self.assertEqual(self.gui.apps_label('game.exe'), 'game.exe')
        self.assertEqual(self.gui.apps_label('a.exe, b.exe, c.exe'), 'a.exe +2')


class DualRoleTests(unittest.TestCase):
    """CapsLock -> Escape when tapped, Ctrl while held."""

    def setUp(self):
        self.remapper = FakeRemapper()
        self.remapper.add_mapping('capslock', 'escape', hold='ctrl')
        self.remapper.apply_settings(kr.Settings(tap_timeout_ms=250))

    def test_quick_tap_sends_the_tap_role(self):
        with MonotonicPatch(self.remapper):
            self.assertTrue(self.remapper.down(CAPS))
            self.assertEqual(self.remapper.sent, [], "nothing is emitted until it resolves")

            self.remapper.clock += 0.05
            self.assertTrue(self.remapper.up(CAPS))

        self.assertEqual(self.remapper.sent, [(ESC, 'down'), (ESC, 'up')])

    def test_holding_and_pressing_another_key_sends_the_hold_role(self):
        with MonotonicPatch(self.remapper):
            self.remapper.down(CAPS)
            self.remapper.clock += 0.4

            self.assertFalse(self.remapper.down(KEY_J), "the other key passes through")
            self.assertEqual(self.remapper.sent, [(int(kr.VirtualKey.VK_CONTROL), 'down')])

            self.remapper.up(KEY_J)
            self.remapper.up(CAPS)

        self.assertEqual(self.remapper.sent[-1], (int(kr.VirtualKey.VK_CONTROL), 'up'))
        self.assertNotIn((ESC, 'down'), self.remapper.sent)

    def test_long_press_alone_sends_the_hold_role_once(self):
        with MonotonicPatch(self.remapper):
            self.remapper.down(CAPS)
            self.remapper.clock += 1.0
            self.remapper.up(CAPS)

        ctrl = int(kr.VirtualKey.VK_CONTROL)
        self.assertEqual(self.remapper.sent, [(ctrl, 'down'), (ctrl, 'up')])

    def test_auto_repeat_does_not_double_fire(self):
        with MonotonicPatch(self.remapper):
            self.remapper.down(CAPS)
            self.remapper.down(CAPS)
            self.remapper.down(CAPS)
            self.remapper.clock += 0.05
            self.remapper.up(CAPS)

        self.assertEqual(self.remapper.sent, [(ESC, 'down'), (ESC, 'up')])

    def test_hold_role_rejected_on_combinations(self):
        self.assertFalse(self.remapper.add_mapping('ctrl+j', 'a', hold='shift'))


class DefaultsTests(unittest.TestCase):

    def test_a_new_remapper_has_no_rules(self):
        """Nothing is blocked or remapped until the user says so."""
        remapper = FakeRemapper()
        self.assertEqual(remapper.list_mappings(), [])
        self.assertEqual(remapper.list_blocked_keys(), [])
        self.assertFalse(remapper.copilot.enabled)
        self.assertEqual(remapper.settings, kr.Settings())

    def test_slash_is_not_blocked_by_default(self):
        """Regression: '/' used to arrive pre-blocked from a stale dev config."""
        remapper = FakeRemapper()
        self.assertFalse(remapper.down(int(kr.VirtualKey.VK_OEM_2)))
        self.assertEqual(remapper.sent, [])

    def test_reset_clears_everything(self):
        remapper = FakeRemapper()
        remapper.add_mapping('capslock', 'escape', hold='ctrl')
        remapper.add_mapping('f1', 'a', app='game.exe')
        remapper.block_key('/')
        remapper.set_copilot(kr.CopilotConfig(enabled=True, mode='keys', value='ralt'))
        remapper.apply_settings(kr.Settings(toggle_hotkey='ctrl+alt+f12', tap_timeout_ms=100))

        remapper.reset_to_defaults()

        self.assertEqual(remapper.list_mappings(), [])
        self.assertEqual(remapper.list_blocked_keys(), [])
        self.assertEqual(remapper.copilot, kr.CopilotConfig())
        self.assertEqual(remapper.settings, kr.Settings())
        self.assertIsNone(remapper._toggle_signature)
        self.assertFalse(remapper._has_app_rules)
        self.assertFalse(remapper._needs_mouse_hook)

    def test_keys_pass_through_after_a_reset(self):
        remapper = FakeRemapper()
        remapper.add_mapping('f13', 'a')
        remapper.block_key('f14')
        remapper.reset_to_defaults()

        self.assertFalse(remapper.down(F13))
        self.assertFalse(remapper.down(int(kr.VirtualKey.VK_F14)))
        self.assertEqual(remapper.sent, [])

    def test_reset_releases_a_key_that_is_still_held(self):
        remapper = FakeRemapper()
        remapper.add_mapping('f13', 'a')
        remapper.down(F13)
        remapper.reset_to_defaults()
        self.assertIn((KEY_A, 'up'), remapper.sent)

    def test_reset_is_persisted_as_an_empty_config(self):
        path = Path(tempfile.mkdtemp()) / "config.json"
        remapper = FakeRemapper()
        remapper.add_mapping('f13', 'a')
        remapper.save_config(path)

        remapper.reset_to_defaults()
        remapper.save_config(path)

        reloaded = FakeRemapper()
        reloaded.load_config(path)
        self.assertEqual(reloaded.list_mappings(), [])
        self.assertEqual(reloaded.settings, kr.Settings())

    def test_version_is_reported(self):
        self.assertRegex(kr.__version__, r'^\d+\.\d+\.\d+$')


class PauseTests(unittest.TestCase):

    def setUp(self):
        self.remapper = FakeRemapper()
        self.remapper.add_mapping('f13', 'a')
        self.remapper.apply_settings(kr.Settings(toggle_hotkey='ctrl+alt+f12'))

    def _press_hotkey(self):
        self.remapper.down(LCTRL)
        self.remapper.down(int(kr.VirtualKey.VK_LMENU))
        swallowed = self.remapper.down(int(kr.VirtualKey.VK_F12))
        self.remapper.up(int(kr.VirtualKey.VK_F12))
        self.remapper.up(int(kr.VirtualKey.VK_LMENU))
        self.remapper.up(LCTRL)
        return swallowed

    def test_hotkey_pauses_and_resumes(self):
        self.assertTrue(self._press_hotkey())
        self.assertTrue(self.remapper.paused)

        self.remapper.sent.clear()
        self.assertFalse(self.remapper.down(F13), "mappings are inert while paused")
        self.assertEqual(self.remapper.sent, [])

        self.assertTrue(self._press_hotkey())
        self.assertFalse(self.remapper.paused)
        self.assertTrue(self.remapper.down(F13))

    def test_pausing_releases_a_key_that_is_still_held(self):
        """Otherwise the injected target stays stuck down forever."""
        self.remapper.down(F13)
        self.assertEqual(self.remapper.sent, [(KEY_A, 'down')])

        self._press_hotkey()
        self.assertIn((KEY_A, 'up'), self.remapper.sent)

    def test_release_of_a_key_held_across_a_pause_is_still_swallowed(self):
        self.remapper.down(F13)
        self._press_hotkey()
        self.assertFalse(
            self.remapper.up(F13),
            "the source was released after the pause cleared it, so it passes through"
        )

    def test_toggle_hotkey_release_is_swallowed(self):
        self._press_hotkey()
        self.assertNotIn((int(kr.VirtualKey.VK_F12), 'down'), self.remapper.sent)

    def test_pause_callback_fires(self):
        seen = []
        self.remapper.on_pause_changed = seen.append
        self._press_hotkey()
        self.assertEqual(seen, [True])

    def test_invalid_hotkey_rejected(self):
        self.assertFalse(self.remapper.apply_settings(kr.Settings(toggle_hotkey='notakey')))


class CopilotTests(unittest.TestCase):

    def setUp(self):
        self.remapper = FakeRemapper()

    def _press_copilot(self):
        """What the firmware emits: Shift down, Win down, F23 down/up, releases."""
        self.remapper.down(LSHIFT)
        self.remapper.down(LWIN)
        swallowed = self.remapper.down(F23)
        self.remapper.up(F23)
        self.remapper.up(LWIN)
        self.remapper.up(LSHIFT)
        return swallowed

    def test_disable_mode_swallows_and_kills_the_start_menu(self):
        self.remapper.set_copilot(kr.CopilotConfig(enabled=True, mode='disable'))
        self.assertTrue(self._press_copilot())
        self.assertEqual(
            self.remapper.sent,
            [(kr.DUMMY_KEY, 'down'), (kr.DUMMY_KEY, 'up')],
            "only the Start-menu neutraliser should be injected"
        )

    def test_keys_mode_releases_physical_modifiers_first(self):
        self.remapper.set_copilot(
            kr.CopilotConfig(enabled=True, mode='keys', value='ctrl+shift+p')
        )
        self._press_copilot()

        sent = self.remapper.sent
        self.assertEqual(sent[0], (kr.DUMMY_KEY, 'down'))
        self.assertIn((LWIN, 'up'), sent)
        self.assertIn((LSHIFT, 'up'), sent)
        self.assertLess(sent.index((LWIN, 'up')), sent.index((0x50, 'down')))
        self.assertEqual(sent[-1], (int(kr.VirtualKey.VK_SHIFT), 'up'))

    def test_modifier_target_is_held_until_the_key_is_released(self):
        """Copilot -> Right Alt should behave like the key it replaced."""
        self.remapper.set_copilot(kr.CopilotConfig(enabled=True, mode='keys', value='ralt'))

        self.remapper.down(LSHIFT)
        self.remapper.down(LWIN)
        self.remapper.down(F23)
        self.assertIn((RALT, 'down'), self.remapper.sent)
        self.assertNotIn((RALT, 'up'), self.remapper.sent)

        self.remapper.up(F23)
        self.assertEqual(self.remapper.sent[-1], (RALT, 'up'))

    def test_menu_key_target_is_treated_as_a_modifier_style_target(self):
        self.remapper.set_copilot(kr.CopilotConfig(enabled=True, mode='keys', value='apps'))
        self.remapper.down(LSHIFT)
        self.remapper.down(LWIN)
        self.remapper.down(F23)
        self.remapper.up(F23)
        self.assertIn((APPS, 'down'), self.remapper.sent)
        self.assertEqual(self.remapper.sent[-1], (APPS, 'up'))

    def test_non_modifier_target_is_a_one_shot_tap(self):
        self.remapper.set_copilot(kr.CopilotConfig(enabled=True, mode='keys', value='f13'))
        self.remapper.down(LSHIFT)
        self.remapper.down(LWIN)
        self.remapper.down(F23)
        self.assertIn((F13, 'down'), self.remapper.sent)
        self.assertIn((F13, 'up'), self.remapper.sent)

    def test_passthrough_leaves_the_chord_alone(self):
        self.remapper.set_copilot(kr.CopilotConfig(enabled=True, mode='passthrough'))
        self.assertFalse(self._press_copilot())
        self.assertEqual(self.remapper.sent, [])

    def test_wrong_chord_does_not_trigger(self):
        self.remapper.set_copilot(kr.CopilotConfig(enabled=True, mode='disable'))
        self.remapper.down(LSHIFT)
        self.assertFalse(self.remapper.down(F23), "Win is missing, so this is not the chord")

    def test_invalid_target_keys_rejected(self):
        self.assertFalse(
            self.remapper.set_copilot(kr.CopilotConfig(enabled=True, mode='keys', value='nope'))
        )

    def test_launch_mode_requires_a_value(self):
        self.assertFalse(
            self.remapper.set_copilot(kr.CopilotConfig(enabled=True, mode='launch', value='  '))
        )

    def test_chord_text_is_stable(self):
        config = kr.CopilotConfig(modifiers=('win', 'shift'), key=F23)
        self.assertEqual(config.chord_text(), 'SHIFT+WIN+F23')


class CaptureTests(unittest.TestCase):

    def setUp(self):
        self.remapper = FakeRemapper()
        self.captured = []
        self.remapper._capture_callback = self.captured.append

    def test_capture_reports_modifier_families_and_key(self):
        self.remapper.down(LSHIFT)
        self.remapper.down(LWIN)
        self.assertTrue(self.remapper.down(F23), "everything is swallowed while capturing")

        self.assertEqual(
            self.captured,
            [kr.CapturedChord(modifiers=('shift', 'win'), vk=F23, scan_code=0)]
        )
        self.assertIsNone(self.remapper._capture_callback)

    def test_capture_records_the_scan_code(self):
        self.remapper.down(F23, scan=0x6E)
        self.assertEqual(self.captured[0].scan_code, 0x6E)
        self.assertEqual(self.captured[0].hardware_text(), 'vk 0x86 \u00b7 scan 0x6E')

    def test_capture_of_an_unnamed_key_is_still_mappable(self):
        self.remapper.down(0x97)  # a code with no friendly name
        chord = self.captured[0]
        self.assertFalse(chord.is_named_key())
        self.assertEqual(chord.key_string(), 'vk0x97')
        self.assertEqual(
            FakeRemapper().parse_key_string(chord.key_string()), (0x97,)
        )

    def test_escape_cancels(self):
        self.remapper.down(ESC)
        self.assertEqual(self.captured, [None])

    def test_remaining_key_releases_are_drained(self):
        self.remapper.down(LWIN)
        self.remapper.down(F23)
        self.assertTrue(self.remapper.up(F23), "the tail of the chord must not leak")
        self.assertTrue(self.remapper.up(LWIN))
        self.assertFalse(self.remapper._capture_drain)


class RawKeyCodeTests(unittest.TestCase):
    """Keyboards send keys we have no name for - especially under Fn."""

    def setUp(self):
        self.remapper = FakeRemapper()

    def test_hex_code_is_parsed(self):
        self.assertEqual(self.remapper.parse_key_string('vk0x5d'), (0x5D,))

    def test_decimal_code_is_parsed(self):
        self.assertEqual(self.remapper.parse_key_string('vk93'), (93,))

    def test_code_out_of_range_rejected(self):
        with self.assertRaises(ValueError):
            self.remapper.parse_key_string('vk0x1FF')

    def test_unnamed_code_round_trips_through_a_rule(self):
        self.assertTrue(self.remapper.add_mapping('vk0x97', 'a'))
        self.assertEqual(self.remapper.list_mappings()[0]['source'], 'VK0X97')
        self.assertTrue(self.remapper.down(0x97))
        self.assertEqual(self.remapper.sent, [(KEY_A, 'down')])

    def test_named_keys_still_win(self):
        self.assertEqual(kr.vk_name(F23), 'f23')


class FnKeyNotSupportedTests(unittest.TestCase):
    """
    Fn is deliberately not a modifier.

    Nearly every keyboard handles Fn in its own controller and never tells
    Windows, so an "fn" that parsed but never matched would be a trap. These
    guard against it creeping back in.
    """

    def setUp(self):
        self.remapper = FakeRemapper()

    def test_fn_is_not_a_key_name(self):
        with self.assertRaises(ValueError):
            self.remapper.parse_key_string('fn')

    def test_fn_combination_is_rejected_outright(self):
        with self.assertRaises(ValueError):
            self.remapper.parse_key_string('fn+f12')

    def test_a_rule_using_fn_cannot_be_added(self):
        self.assertFalse(self.remapper.add_mapping('fn+f12', 'mute'))
        self.assertEqual(self.remapper.list_mappings(), [])

    def test_no_fn_modifier_family(self):
        self.assertNotIn('fn', kr.MODIFIER_FAMILY.values())
        self.assertNotIn('fn', kr.FAMILY_GENERIC_VK)

    def test_the_limitation_is_documented_in_the_code(self):
        notice = kr.FN_KEY_NOTICE.lower()
        self.assertIn('fn', notice)
        self.assertIn('combination', notice)

    def test_settings_no_longer_carry_a_learned_fn_code(self):
        fields = {f.name for f in __import__('dataclasses').fields(kr.Settings)}
        self.assertNotIn('fn_vk', fields)
        self.assertNotIn('fn_scan', fields)

    def test_an_old_config_with_fn_fields_still_loads(self):
        """Anyone who ran the build that had Fn detection must not be stranded."""
        path = Path(tempfile.mkdtemp()) / "old.json"
        path.write_text(json.dumps({
            "version": 5,
            "mappings": [{"source": "F13", "target": "A", "enabled": True}],
            "settings": {"tap_timeout_ms": 200, "fn_vk": 255, "fn_scan": 93},
        }), encoding='utf-8')

        loaded = FakeRemapper()
        self.assertTrue(loaded.load_config(path))
        self.assertEqual(loaded.settings.tap_timeout_ms, 200)
        self.assertEqual(len(loaded.list_mappings()), 1)

    def test_an_old_config_with_an_fn_rule_skips_just_that_rule(self):
        path = Path(tempfile.mkdtemp()) / "oldrule.json"
        path.write_text(json.dumps({
            "version": 5,
            "mappings": [
                {"source": "FN+F12", "target": "", "action": "launch",
                 "value": "calc.exe", "enabled": True},
                {"source": "F13", "target": "A", "enabled": True},
            ],
        }), encoding='utf-8')

        loaded = FakeRemapper()
        self.assertTrue(loaded.load_config(path), "one bad rule must not fail the load")
        sources = [m['source'] for m in loaded.list_mappings()]
        self.assertEqual(sources, ['F13'])


class TypeTextTests(unittest.TestCase):
    """
    "text" rules type characters rather than keys, so the keyboard layout
    cannot change what comes out - the reason the action exists.
    """

    RCTRL = int(kr.VirtualKey.VK_RCONTROL)

    def setUp(self):
        self.remapper = FakeRemapper()

    def test_key_types_its_text_and_is_swallowed(self):
        self.assertTrue(self.remapper.add_mapping('f13', '', action='text', value='.'))
        self.assertTrue(self.remapper.down(F13))
        self.assertEqual(self.remapper.typed, ['.'])
        self.assertEqual(self.remapper.sent, [], "no virtual key is sent at all")
        self.assertTrue(self.remapper.up(F13), "the release is swallowed too")

    def test_the_period_and_comma_setup_from_the_bug_report(self):
        """rctrl types '.', shift+rctrl types ',' - whatever the layout."""
        self.remapper.add_mapping('rctrl', '', action='text', value='.')
        self.remapper.add_mapping('shift+rctrl', '', action='text', value=',')

        self.remapper.down(self.RCTRL)
        self.remapper.up(self.RCTRL)
        self.remapper.down(LSHIFT)
        self.remapper.down(self.RCTRL)

        self.assertEqual(self.remapper.typed, ['.', ','])

    def test_holding_the_key_repeats_the_text(self):
        self.remapper.add_mapping('f13', '', action='text', value='.')
        for _ in range(3):
            self.remapper.down(F13)   # auto-repeat delivers repeated key-downs
        self.assertEqual(self.remapper.typed, ['.', '.', '.'])

    def test_whitespace_is_kept(self):
        self.remapper.add_mapping('f13', '', action='text', value=', ')
        self.remapper.down(F13)
        self.assertEqual(self.remapper.typed, [', '])

    def test_a_lone_space_is_valid_text(self):
        self.assertTrue(self.remapper.add_mapping('f13', '', action='text', value=' '))

    def test_empty_text_is_rejected(self):
        self.assertFalse(self.remapper.add_mapping('f13', '', action='text', value=''))

    def test_text_expansion(self):
        self.remapper.add_mapping('ctrl+alt+m', '', action='text', value='me@example.com')
        self.remapper.down(LCTRL)
        self.remapper.down(int(kr.VirtualKey.VK_LMENU))
        self.remapper.down(0x4D)
        self.assertEqual(self.remapper.typed, ['me@example.com'])

    def test_hold_roles_do_not_mix_with_text(self):
        self.assertFalse(self.remapper.add_mapping(
            'capslock', '', hold='ctrl', action='text', value='.'))

    # --- the Settings switch ----------------------------------------------

    def test_switching_typing_off_lets_the_key_through(self):
        self.remapper.add_mapping('f13', '', action='text', value='.')
        self.remapper.apply_settings(kr.Settings(type_text_enabled=False))

        self.assertFalse(self.remapper.down(F13), "the physical key does its normal job")
        self.assertEqual(self.remapper.typed, [])
        self.assertEqual(len(self.remapper.list_mappings()), 1, "the rule is kept, not deleted")

    def test_switching_typing_back_on_restores_it(self):
        self.remapper.add_mapping('f13', '', action='text', value='.')
        self.remapper.apply_settings(kr.Settings(type_text_enabled=False))
        self.remapper.down(F13)
        self.remapper.up(F13)

        self.remapper.apply_settings(kr.Settings(type_text_enabled=True))
        self.assertTrue(self.remapper.down(F13))
        self.assertEqual(self.remapper.typed, ['.'])

    def test_the_switch_leaves_other_rules_alone(self):
        self.remapper.add_mapping('f13', '', action='text', value='.')
        self.remapper.add_mapping('f14', 'a')
        self.remapper.apply_settings(kr.Settings(type_text_enabled=False))

        self.assertTrue(self.remapper.down(int(kr.VirtualKey.VK_F14)))
        self.assertEqual(self.remapper.sent, [(KEY_A, 'down')])

    def test_the_switch_does_not_disable_blocks(self):
        self.remapper.block_key('f13')
        self.remapper.apply_settings(kr.Settings(type_text_enabled=False))
        self.assertTrue(self.remapper.down(F13))

    def test_switch_defaults_on_and_survives_a_save(self):
        self.assertTrue(kr.Settings().type_text_enabled)
        path = Path(tempfile.mkdtemp()) / "text.json"
        self.remapper.apply_settings(kr.Settings(type_text_enabled=False))
        self.remapper.save_config(path)

        loaded = FakeRemapper()
        loaded.load_config(path)
        self.assertFalse(loaded.settings.type_text_enabled)

    def test_older_configs_have_typing_on(self):
        self.assertTrue(kr.settings_from_dict({"tap_timeout_ms": 200}).type_text_enabled)

    # --- persistence and display -----------------------------------------

    def test_text_rule_round_trips_exactly(self):
        path = Path(tempfile.mkdtemp()) / "rules.json"
        self.remapper.add_mapping('f13', '', action='text', value=', ')
        self.remapper.add_mapping('f14', '', action='text', value='ю — €')
        self.remapper.save_config(path)

        loaded = FakeRemapper()
        loaded.load_config(path)
        self.assertEqual(loaded.list_mappings(), self.remapper.list_mappings())
        values = [m['value'] for m in loaded.list_mappings()]
        self.assertEqual(values, [', ', 'ю — €'])

    def test_listed_target_shows_the_text(self):
        self.remapper.add_mapping('f13', '', action='text', value='.')
        self.assertEqual(self.remapper.list_mappings()[0]['display_target'], '✎ “.”')

    def test_test_button_types_immediately(self):
        self.remapper.run_action('text', 'hi')
        self.assertEqual(self.remapper.typed, ['hi'])


class UnicodeInjectionTests(unittest.TestCase):
    """The real _send_text, with SendInput captured instead of called."""

    def setUp(self):
        self.calls = []
        self.original = kr.user32.SendInput

        def capture(count, events, size):
            self.calls.append([
                (events[i].union.ki.wVk, events[i].union.ki.wScan,
                 events[i].union.ki.dwFlags, events[i].union.ki.dwExtraInfo)
                for i in range(count)
            ])
            return count

        kr.user32.SendInput = capture
        self.addCleanup(self._restore)
        self.remapper = kr.KeyRemapper()

    def _restore(self):
        kr.user32.SendInput = self.original

    def test_each_character_is_a_unicode_down_up_pair(self):
        self.remapper._send_text('.,')
        marker = self.remapper._injection_marker
        self.assertEqual(self.calls, [[
            (0, ord('.'), kr.KEYEVENTF_UNICODE, marker),
            (0, ord('.'), kr.KEYEVENTF_UNICODE | kr.KEYEVENTF_KEYUP, marker),
            (0, ord(','), kr.KEYEVENTF_UNICODE, marker),
            (0, ord(','), kr.KEYEVENTF_UNICODE | kr.KEYEVENTF_KEYUP, marker),
        ]])

    def test_no_virtual_key_is_involved(self):
        """wVk = 0 is what makes the result immune to the keyboard layout."""
        self.remapper._send_text('ю.')
        self.assertTrue(all(event[0] == 0 for event in self.calls[0]))

    def test_whole_text_goes_in_one_call(self):
        """One SendInput call, so other input cannot interleave with it."""
        self.remapper._send_text('hello world')
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(self.calls[0]), 22)

    def test_emoji_is_sent_as_a_surrogate_pair(self):
        self.remapper._send_text('😀')
        units = [event[1] for event in self.calls[0] if not event[2] & kr.KEYEVENTF_KEYUP]
        self.assertEqual(units, [0xD83D, 0xDE00])

    def test_injected_text_is_tagged_as_ours(self):
        """The hook must skip its own packets or a rule could trigger itself."""
        self.remapper._send_text('.')
        self.assertTrue(all(e[3] == self.remapper._injection_marker for e in self.calls[0]))

    def test_empty_text_sends_nothing(self):
        self.remapper._send_text('')
        self.assertEqual(self.calls, [])


class KeyReferenceTests(unittest.TestCase):
    """The key list users browse must match what the parser really accepts."""

    def setUp(self):
        self.reference = kr.key_reference()
        self.keys = [key for group in self.reference for key in group['keys']]

    def test_every_accepted_name_is_documented(self):
        documented = {k['name'] for k in self.keys} | {a for k in self.keys for a in k['aliases']}
        self.assertEqual(set(kr.KEY_NAME_TO_VK) - documented, set(),
                         "a key name the parser accepts is missing from the reference")

    def test_every_listed_name_parses(self):
        remapper = FakeRemapper()
        for key in self.keys:
            with self.subTest(key=key['name']):
                remapper.parse_key_string(key['name'])

    def test_no_key_is_listed_twice(self):
        names = [k['name'] for k in self.keys]
        self.assertEqual(len(names), len(set(names)))

    def test_every_key_has_a_readable_label(self):
        for key in self.keys:
            with self.subTest(key=key['name']):
                self.assertTrue(key['label'].strip())

    def test_aliases_point_at_the_same_key(self):
        escape = next(k for k in self.keys if k['name'] == 'escape')
        self.assertEqual(escape['aliases'], ['esc'])
        self.assertEqual(kr.KEY_NAME_TO_VK['esc'], kr.KEY_NAME_TO_VK['escape'])

    def test_listed_names_are_never_shown_as_aliases_of_each_other(self):
        """win and lwin share a code, but both are listed in their own right."""
        win = next(k for k in self.keys if k['name'] == 'win')
        self.assertNotIn('lwin', win['aliases'])

    def test_every_key_can_be_sent(self):
        self.assertTrue(all(k['target'] for k in self.keys))

    def test_only_left_and_right_click_are_barred_as_a_source(self):
        barred = {k['name'] for k in self.keys if not k['source']}
        self.assertEqual(barred, {'leftclick', 'rightclick'})

    def test_fn_is_not_offered(self):
        self.assertNotIn('fn', {k['name'] for k in self.keys})


class NumpadShiftTests(unittest.TestCase):
    """
    Windows' Shift+Numpad trick, replayed from sequences recorded on a live
    hook (NumLock on). ``game()`` is what an application actually receives:
    every event the hook lets through, plus every key the remapper sends.
    """

    V = kr.VirtualKey
    LSHIFT, RSHIFT = int(V.VK_LSHIFT), int(V.VK_RSHIFT)
    UP, HOME, PGUP, CLEAR = int(V.VK_UP), int(V.VK_HOME), int(V.VK_PRIOR), int(V.VK_CLEAR)
    NUM8, NUM7, NUM9, NUM5 = (int(V.VK_NUMPAD8), int(V.VK_NUMPAD7),
                              int(V.VK_NUMPAD9), int(V.VK_NUMPAD5))

    # (direction, vk, scan code, extended) exactly as the hook reported them
    SHIFT_NUM8 = [
        ('down', LSHIFT, 0x02A, False),
        ('up', LSHIFT, 0x22A, False),       # fake release
        ('down', UP, 0x048, False),
        ('up', UP, 0x048, False),
        ('down', LSHIFT, 0x02A, False),     # Windows pressing Shift again
        ('up', LSHIFT, 0x02A, False),       # the user letting go
    ]

    def setUp(self):
        self.remapper = FakeRemapper()
        self.enable(True)

    def enable(self, on):
        self.remapper.apply_settings(kr.Settings(numpad_ignores_shift=on))

    def game(self, events):
        delivered = []
        for direction, vk, scan, extended in events:
            before = len(self.remapper.sent)
            swallowed = self.remapper._handle_key_event(
                vk, direction == 'down', direction == 'up', scan, extended)
            delivered += [(d, v) for v, d in self.remapper.sent[before:]]
            if not swallowed:
                delivered.append((direction, vk))
        return delivered

    def shift_released_while_numpad_down(self, delivered, shift):
        """Did the game see Shift let go between the digit's down and up?"""
        numpad_down = False
        for direction, vk in delivered:
            if vk in (self.NUM8, self.NUM7, self.NUM9, self.NUM5):
                numpad_down = direction == 'down'
            elif vk == shift and direction == 'up' and numpad_down:
                return True
        return False

    # --- the recorded sequences --------------------------------------------

    def test_shift_numpad8_arrives_as_numpad8_with_shift_held(self):
        delivered = self.game(self.SHIFT_NUM8)
        self.assertIn(('down', self.NUM8), delivered)
        self.assertIn(('up', self.NUM8), delivered)
        self.assertNotIn(('down', self.UP), delivered, "no arrow key reaches the game")
        self.assertFalse(self.shift_released_while_numpad_down(delivered, self.LSHIFT))
        self.assertEqual(delivered.count(('up', self.LSHIFT)), 1,
                         "Shift is released once - when the user lets go")

    def test_right_shift(self):
        delivered = self.game([
            ('down', self.RSHIFT, 0x036, True),
            ('up', self.RSHIFT, 0x236, True),      # fake release, right side
            ('down', self.UP, 0x048, False),
            ('up', self.UP, 0x048, False),
            ('down', self.RSHIFT, 0x036, True),
            ('up', self.RSHIFT, 0x036, True),
        ])
        self.assertIn(('down', self.NUM8), delivered)
        self.assertEqual(delivered.count(('up', self.RSHIFT)), 1)

    def test_holding_the_key_repeats_the_digit(self):
        delivered = self.game([
            ('down', self.LSHIFT, 0x02A, False),
            ('up', self.LSHIFT, 0x22A, False),
            ('down', self.UP, 0x048, False),
            ('down', self.UP, 0x048, False),       # auto-repeat: no new fake
            ('down', self.UP, 0x048, False),
            ('up', self.UP, 0x048, False),
            ('down', self.LSHIFT, 0x02A, False),
            ('up', self.LSHIFT, 0x02A, False),
        ])
        self.assertEqual(delivered.count(('down', self.NUM8)), 3)
        self.assertEqual(delivered.count(('up', self.NUM8)), 1)
        self.assertNotIn(('down', self.UP), delivered)

    def test_two_numpad_keys_at_once(self):
        """Windows interleaves several fakes, including fake *presses*."""
        delivered = self.game([
            ('down', self.LSHIFT, 0x02A, False),
            ('up', self.LSHIFT, 0x22A, False),
            ('down', self.UP, 0x048, False),
            ('down', self.LSHIFT, 0x22A, False),   # fake press
            ('up', self.LSHIFT, 0x22A, False),
            ('down', self.PGUP, 0x049, False),
            ('up', self.PGUP, 0x049, False),
            ('down', self.LSHIFT, 0x02A, False),
            ('up', self.LSHIFT, 0x22A, False),
            ('up', self.UP, 0x048, False),
            ('down', self.LSHIFT, 0x22A, False),
            ('up', self.LSHIFT, 0x02A, False),
        ])
        for digit in (self.NUM8, self.NUM9):
            self.assertIn(('down', digit), delivered)
            self.assertIn(('up', digit), delivered)
        self.assertNotIn(('down', self.UP), delivered)
        self.assertNotIn(('down', self.PGUP), delivered)
        self.assertFalse(self.shift_released_while_numpad_down(delivered, self.LSHIFT))

    def test_numpad5_which_windows_calls_clear(self):
        delivered = self.game([
            ('down', self.LSHIFT, 0x02A, False), ('up', self.LSHIFT, 0x22A, False),
            ('down', self.CLEAR, 0x04C, False), ('up', self.CLEAR, 0x04C, False),
        ])
        self.assertIn(('down', self.NUM5), delivered)

    def test_every_numpad_key_maps_to_its_digit(self):
        pairs = {
            'insert': 'num0', 'end': 'num1', 'down': 'num2', 'pagedown': 'num3',
            'left': 'num4', 'right': 'num6', 'home': 'num7', 'up': 'num8',
            'pageup': 'num9', 'delete': 'numdecimal',
        }
        for nav, digit in pairs.items():
            nav_vk = int(kr.KEY_NAME_TO_VK[nav])
            with self.subTest(nav=nav):
                self.assertEqual(kr.NUMPAD_NAV_TO_DIGIT[nav_vk], int(kr.KEY_NAME_TO_VK[digit]))
        self.assertEqual(kr.NUMPAD_NAV_TO_DIGIT[self.CLEAR], self.NUM5)

    # --- what must be left alone --------------------------------------------

    def test_real_arrow_keys_are_never_touched(self):
        """The arrow cluster is extended, and Windows fakes nothing for it."""
        delivered = self.game([
            ('down', self.LSHIFT, 0x02A, False),
            ('down', self.UP, 0x048, True),
            ('up', self.UP, 0x048, True),
            ('up', self.LSHIFT, 0x02A, False),
        ])
        self.assertEqual(delivered, [('down', self.LSHIFT), ('down', self.UP),
                                     ('up', self.UP), ('up', self.LSHIFT)])

    def test_numlock_off_navigation_is_left_alone(self):
        """NumLock off: Shift+numpad arrow selects text; no fake Shift, no change."""
        delivered = self.game([
            ('down', self.LSHIFT, 0x02A, False),
            ('down', self.UP, 0x048, False),
            ('up', self.UP, 0x048, False),
            ('up', self.LSHIFT, 0x02A, False),
        ])
        self.assertIn(('down', self.UP), delivered)
        self.assertNotIn(('down', self.NUM8), delivered)

    def test_off_by_default(self):
        self.assertFalse(kr.Settings().numpad_ignores_shift)
        self.assertFalse(kr.settings_from_dict({}).numpad_ignores_shift)

    def test_switched_off_windows_behaves_as_usual(self):
        self.enable(False)
        delivered = self.game(self.SHIFT_NUM8)
        self.assertIn(('up', self.LSHIFT), delivered[:2], "the fake release goes through")
        self.assertIn(('down', self.UP), delivered)
        self.assertNotIn(('down', self.NUM8), delivered)

    def test_paused_windows_behaves_as_usual(self):
        self.remapper.set_paused(True)
        delivered = self.game(self.SHIFT_NUM8)
        self.assertIn(('down', self.UP), delivered)

    # --- interaction with the rest of the engine ----------------------------

    def test_rules_see_the_real_digit(self):
        self.remapper.add_mapping('shift+num8', 'f13')
        delivered = self.game(self.SHIFT_NUM8)
        self.assertIn(('down', F13), delivered)
        self.assertNotIn(('down', self.NUM8), delivered, "the rule replaced it")

    def test_a_blocked_digit_stays_blocked(self):
        # Blocks match modifiers exactly, so it is shift+num8 that is pressed
        self.remapper.block_key('shift+num8')
        delivered = self.game(self.SHIFT_NUM8)
        self.assertNotIn(('down', self.NUM8), delivered)
        self.assertNotIn(('down', self.UP), delivered)

    def test_switching_off_mid_press_does_not_leave_the_digit_stuck(self):
        delivered = self.game(self.SHIFT_NUM8[:3])      # Shift, fake up, Num8 down
        self.enable(False)
        delivered += self.game(self.SHIFT_NUM8[3:])
        self.assertIn(('up', self.NUM8), delivered)

    def test_pausing_releases_a_held_digit(self):
        self.game(self.SHIFT_NUM8[:3])
        self.remapper.sent.clear()
        self.remapper.set_paused(True)
        self.assertIn((self.NUM8, 'up'), self.remapper.sent)

    def test_detect_records_the_digit(self):
        captured = []
        self.remapper._capture_callback = captured.append
        self.game(self.SHIFT_NUM8[:3])
        self.assertEqual(captured[0].key_string(), 'shift+num8')

    def test_setting_survives_a_save(self):
        path = Path(tempfile.mkdtemp()) / "numpad.json"
        self.remapper.save_config(path)
        loaded = FakeRemapper()
        loaded.load_config(path)
        self.assertTrue(loaded.settings.numpad_ignores_shift)

    def test_the_setting_alone_is_reason_to_start(self):
        """Someone who only wants this fix must still be able to press Start."""
        plain = FakeRemapper()
        self.assertFalse(plain.has_work())
        plain.apply_settings(kr.Settings(numpad_ignores_shift=True))
        self.assertTrue(plain.has_work())

    def test_a_copilot_only_setup_is_reason_to_start(self):
        plain = FakeRemapper()
        plain.set_copilot(kr.CopilotConfig(enabled=True, mode='disable'))
        self.assertTrue(plain.has_work())


class FakeLayout:
    """
    A keyboard layout that answers like Windows' VkKeyScanEx / MapVirtualKeyEx.

    ``keys`` is what each punctuation key types unshifted; ``chars`` maps a
    character to (virtual key, shift state) - 1 Shift, 6 AltGr. The tables
    below were read from the real Windows layouts.
    """

    def __init__(self, keys, chars, dead=()):
        self.keys = keys
        self.dead = set(dead)
        self.chars = dict(chars)
        for vk, char in keys.items():
            self.chars.setdefault(char, (vk, 0))

    caps = False

    def char_to_key(self, char, active_only=False):
        if char in self.chars:
            return self.chars[char]
        # Letters, digits and space sit in the same place on both layouts
        if char.isascii() and char.isalpha():
            return ord(char.upper()), 1 if char.isupper() else 0
        if char.isascii() and char.isdigit() or char == ' ':
            return ord(char), 0
        return None

    def caps_lock(self):
        return self.caps

    def is_dead_key(self, vk):
        return vk in self.dead

    def key_to_char(self, vk):
        return self.keys.get(vk)


US_LAYOUT = FakeLayout(
    keys={0xBA: ';', 0xBB: '=', 0xBC: ',', 0xBD: '-', 0xBE: '.', 0xBF: '/', 0xC0: '`',
          0xDB: '[', 0xDC: '\\', 0xDD: ']', 0xDE: "'", 0xE2: '\\'},
    # VkKeyScan finds \ on 0xDC first, so the ISO key never claims it
    chars={'\\': (0xDC, 0), '<': (0xBC, 1), '>': (0xBE, 1), '+': (0xBB, 1),
           '@': (0x32, 1), '?': (0xBF, 1), '!': (0x31, 1)},
)

SPANISH_LAYOUT = FakeLayout(
    keys={0xBA: '`', 0xBB: '+', 0xBC: ',', 0xBD: '-', 0xBE: '.', 0xBF: 'ç', 0xC0: 'ñ',
          0xDB: "'", 0xDC: 'º', 0xDD: '¡', 0xDE: '´', 0xE2: '<'},
    chars={'/': (0x37, 1), ';': (0xBC, 1), '>': (0xE2, 1), '?': (0xDB, 1), '=': (0x30, 1),
           '@': (0x32, 6), '€': (0x35, 6), '[': (0xBA, 6), ']': (0xBB, 6), '\\': (0xDC, 6),
           '¨': (0xDE, 1), '^': (0xBA, 1)},
    dead={0xBA, 0xDE},          # ` ^ and ´ ¨ wait for a vowel
)

SHIFT, CTRL, ALT = (int(kr.VirtualKey.VK_SHIFT), int(kr.VirtualKey.VK_CONTROL),
                    int(kr.VirtualKey.VK_MENU))
OEM_PLUS, OEM_2, OEM_3, OEM_102 = 0xBB, 0xBF, 0xC0, 0xE2


class LayoutTestCase(unittest.TestCase):
    layout = US_LAYOUT

    def setUp(self):
        self.original_layout = kr.keyboard_layout
        kr.keyboard_layout = self.layout
        self.remapper = FakeRemapper()

    def tearDown(self):
        kr.keyboard_layout = self.original_layout

    def parse(self, text):
        return self.remapper.parse_key_string(text)


class EnglishLayoutTests(LayoutTestCase):
    """International support must not change anything on a US keyboard."""

    CLASSIC = [';', '=', ',', '-', '.', '/', '`', '[', '\\', ']', "'"]

    def test_typed_punctuation_means_what_it_always_did(self):
        for char in self.CLASSIC:
            with self.subTest(char=char):
                self.assertEqual(kr.from_typed(char), char)
                self.assertEqual(kr.from_typed(f'ctrl+{char}'), f'ctrl+{char}')

    def test_keys_are_named_and_shown_as_before(self):
        for vk in kr.OEM_KEY_NAMES:
            with self.subTest(vk=hex(vk)):
                self.assertEqual(kr.layout_key_name(vk), kr.vk_name(vk))
                self.assertEqual(kr.key_label(kr.vk_name(vk).upper()), kr.vk_name(vk).upper())

    def test_stored_names_keep_their_old_spelling(self):
        """Configs written by earlier versions and this one must look the same."""
        self.assertEqual(kr.vk_name(OEM_2), '/')
        self.assertEqual(kr.vk_name(OEM_3), '`')
        self.assertEqual(kr.vk_name(OEM_PLUS), '=')

    def test_reference_shows_no_extra_characters(self):
        keys = [k for g in kr.key_reference() for k in g['keys']]
        self.assertEqual([k['name'] for k in keys if k['typed']], [])

    def test_shifted_symbols_become_the_shifted_key(self):
        self.assertEqual(kr.from_typed('<'), 'shift+,')
        self.assertEqual(self.parse('<'), (SHIFT, 0xBC))
        self.assertEqual(kr.from_typed('ctrl++'), 'ctrl+shift+=')

    def test_letters_and_digits_never_consult_the_layout(self):
        self.assertEqual(kr.from_typed('ctrl+a'), 'ctrl+a')
        self.assertEqual(kr.from_typed('shift+7'), 'shift+7')


class SpanishLayoutTests(LayoutTestCase):
    """The keys a Spanish keyboard has, written the way its owner would."""

    layout = SPANISH_LAYOUT

    def test_n_tilde_is_a_key(self):
        self.assertEqual(self.parse('ñ'), (OEM_3,))
        self.assertEqual(self.parse('Ñ'), (OEM_3,))
        self.assertEqual(self.parse('ctrl+ñ'), (CTRL, OEM_3))

    def test_less_than_is_the_key_beside_left_shift(self):
        self.assertEqual(self.parse('<'), (OEM_102,))
        self.assertEqual(self.parse('oem102'), (OEM_102,))

    def test_greater_than_is_shift_and_that_key(self):
        self.assertEqual(self.parse('>'), (SHIFT, OEM_102))
        self.assertEqual(kr.from_typed('>'), 'shift+<')

    def test_shift_is_not_pressed_twice(self):
        self.assertEqual(self.parse('shift+>'), (SHIFT, OEM_102))
        self.assertEqual(self.parse('lshift+>'), (LSHIFT, OEM_102))
        self.assertEqual(kr.from_typed('lshift+>'), 'lshift+<')

    def test_every_spanish_punctuation_key_parses(self):
        for char, vk in [('ç', OEM_2), ('º', 0xDC), ('¡', 0xDD), ('´', 0xDE), ('+', OEM_PLUS)]:
            with self.subTest(char=char):
                self.assertEqual(self.parse(char), (vk,))

    def test_plus_works_as_a_key_after_a_modifier(self):
        self.assertEqual(self.parse('ctrl++'), (CTRL, OEM_PLUS))
        self.assertEqual(self.parse('+'), (OEM_PLUS,))

    def test_typed_slash_means_the_key_that_types_slash(self):
        self.assertEqual(kr.from_typed('/'), 'shift+7')
        self.assertEqual(kr.from_typed('ctrl+/'), 'ctrl+shift+7')

    def test_altgr_symbols_become_ctrl_alt(self):
        self.assertEqual(kr.from_typed('@'), 'ctrl+alt+2')
        self.assertEqual(self.parse(kr.from_typed('€')), (CTRL, ALT, 0x35))

    def test_keys_are_shown_as_printed_on_the_keyboard(self):
        self.assertEqual(kr.layout_key_name(OEM_3), 'ñ')
        self.assertEqual(kr.layout_key_name(OEM_102), '<')
        self.assertEqual(kr.key_label('CTRL+`'), 'CTRL+Ñ')
        self.assertEqual(kr.key_label('OEM102'), '<')
        self.assertEqual(kr.key_label('CTRL+='), 'CTRL++')

    def test_plus_key_mid_combination_keeps_its_name(self):
        written = kr.layout_key_string((OEM_PLUS, KEY_A))
        self.assertEqual(written, 'oemplus+a')
        self.assertEqual(self.parse(written), (OEM_PLUS, KEY_A))

    def test_a_character_that_would_mean_another_key_is_not_used_as_a_name(self):
        """0xBA types ` here, but "`" is the name of the ñ key - so it is oem1."""
        self.assertEqual(kr.layout_key_name(0xBA), 'oem1')
        self.assertEqual(kr.layout_key_name(0xDB), 'oem4')

    def test_what_is_shown_saves_back_as_the_same_key(self):
        """An edit dialog prefilled with key_label must not move the rule."""
        for vk in kr.OEM_KEY_NAMES:
            with self.subTest(vk=hex(vk)):
                shown = kr.key_label(kr.vk_name(vk).upper())
                self.assertEqual(self.parse(kr.from_typed(shown)), (vk,))

    def test_converted_text_means_the_key_that_was_typed(self):
        """from_typed's output is parsed as stored names - it must not drift."""
        for char in ['`', "'", '´', '<', '+', '-', '.', ',']:
            with self.subTest(char=char):
                self.assertEqual(self.parse(kr.from_typed(char)),
                                 (SPANISH_LAYOUT.chars[char][0],))

    def test_rules_are_stored_as_fixed_keys(self):
        """A saved rule must not change meaning when the layout does."""
        self.remapper.add_mapping(kr.from_typed('ñ'), 'escape')
        self.remapper.block_key(kr.from_typed('<'))
        path = Path(tempfile.mkdtemp()) / "config.json"
        self.remapper.save_config(path)
        saved = json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual(saved['mappings'][0]['source'], '`')
        self.assertEqual(saved['blocked_keys'][0]['key'], 'OEM102')

        kr.keyboard_layout = US_LAYOUT
        reloaded = FakeRemapper()
        self.assertTrue(reloaded.load_config(path))
        self.assertTrue(reloaded.down(OEM_3))
        self.assertEqual(reloaded.sent, [(ESC, 'down')])
        self.assertTrue(reloaded.down(OEM_102))

    def test_the_hook_remaps_the_spanish_keys(self):
        self.remapper.add_mapping(kr.from_typed('<'), 'escape')
        self.remapper.add_mapping(kr.from_typed('ñ'), kr.from_typed('>'))
        self.assertTrue(self.remapper.down(OEM_102))
        self.assertEqual(self.remapper.sent, [(ESC, 'down')])
        self.remapper.sent.clear()
        self.assertTrue(self.remapper.down(OEM_3))
        self.assertEqual(self.remapper.sent, [(SHIFT, 'down'), (OEM_102, 'down')])

    def test_reference_shows_what_each_key_types(self):
        keys = {k['name']: k for g in kr.key_reference() for k in g['keys']}
        self.assertEqual(keys['grave']['typed'], 'ñ')
        self.assertEqual(keys['slash']['typed'], 'ç')
        self.assertEqual(keys['oem102']['typed'], '')   # its label already says <

    def test_conflicts_are_described_as_the_keyboard_shows_them(self):
        self.remapper.block_key(kr.from_typed('ñ'))
        self.assertIn('Ñ', self.remapper.find_conflict('ñ'))

    def test_a_character_on_no_layout_is_refused(self):
        with self.assertRaises(ValueError):
            self.parse('ж')
        self.assertEqual(kr.from_typed('ж'), 'ж')     # left for the parser to refuse


class NoLayoutTests(LayoutTestCase):
    """If Windows cannot be asked, every named key still works."""

    layout = FakeLayout(keys={}, chars={})

    def test_names_still_parse(self):
        self.assertEqual(self.parse('ctrl+/'), (CTRL, OEM_2))
        self.assertEqual(self.parse('oem102'), (OEM_102,))
        self.assertEqual(kr.from_typed('ctrl+/'), 'ctrl+/')

    def test_keys_fall_back_to_their_usual_names(self):
        for vk in kr.OEM_KEY_NAMES:
            with self.subTest(vk=hex(vk)):
                self.assertEqual(kr.layout_key_name(vk), kr.vk_name(vk))


class TypeAsKeysTests(LayoutTestCase):
    """
    "Type text" with "send as key presses": for Blender, which ignores Unicode
    characters. Checked live: Blender 5.3 received nothing from a Unicode text
    rule, and every key of a ctrl+z rule.
    """

    layout = US_LAYOUT

    def setUp(self):
        super().setUp()
        self.layout.caps = False
        self.addCleanup(setattr, self.layout, 'caps', False)

    def typed_by(self, text):
        self.remapper.add_mapping('f13', '', action='text', value=text, as_keys=True)
        self.remapper.down(F13)
        self.remapper.up(F13)
        return self.remapper.sent

    @staticmethod
    def press(vk, *modifiers):
        return ([(m, 'down') for m in modifiers] + [(vk, 'down'), (vk, 'up')]
                + [(m, 'up') for m in reversed(modifiers)])

    def test_each_character_is_its_key(self):
        self.assertEqual(self.typed_by('Hi!'),
                         self.press(ord('H'), SHIFT) + self.press(ord('I'))
                         + self.press(ord('1'), SHIFT))
        self.assertEqual(self.remapper.typed, [], "nothing went as Unicode")

    def test_line_breaks_and_tabs_are_enter_and_tab(self):
        enter, tab = int(kr.VirtualKey.VK_RETURN), int(kr.VirtualKey.VK_TAB)
        self.assertEqual(self.typed_by('a\r\n\tb'),
                         self.press(ord('A')) + self.press(enter) + self.press(tab)
                         + self.press(ord('B')))

    def test_caps_lock_is_allowed_for(self):
        self.layout.caps = True
        self.assertEqual(self.typed_by('aB1'),
                         self.press(ord('A'), SHIFT) + self.press(ord('B'))
                         + self.press(ord('1')))

    def test_a_character_the_layout_lacks_goes_as_a_character(self):
        self.assertEqual(self.typed_by('ж'), [])
        self.assertEqual(self.remapper.typed, ['ж'])

    def test_held_modifiers_are_let_go_and_pressed_again(self):
        """A held Ctrl would turn the letters into shortcuts - and the user is
        still holding it afterwards, for whatever they press next."""
        self.remapper.add_mapping('ctrl+f13', '', action='text', value='a', as_keys=True)
        self.remapper.down(LCTRL)
        self.remapper.down(F13)
        self.assertEqual(self.remapper.sent,
                         [(LCTRL, 'up')] + self.press(ord('A')) + [(LCTRL, 'down')])
        self.remapper.sent.clear()
        self.assertFalse(self.remapper.up(LCTRL), "the real release goes through untouched")
        self.assertEqual(self.remapper.sent, [])

    def test_a_restored_alt_gets_a_dummy_key_on_release(self):
        """Alt pressed and released with nothing between opens the menu bar."""
        dummy = kr.DUMMY_KEY
        self.remapper.add_mapping('alt+f13', '', action='text', value='a', as_keys=True)
        self.remapper.down(LALT)
        self.remapper.down(F13)
        self.assertEqual(self.remapper.sent[:3], [(dummy, 'down'), (dummy, 'up'), (LALT, 'up')])
        self.assertEqual(self.remapper.sent[-1], (LALT, 'down'))
        self.remapper.sent.clear()
        self.assertTrue(self.remapper.up(LALT), "swallowed, and sent again after the dummy")
        self.assertEqual(self.remapper.sent, [(dummy, 'down'), (dummy, 'up'), (LALT, 'up')])
        self.remapper.sent.clear()
        self.remapper.down(LALT)
        self.assertFalse(self.remapper.up(LALT), "only that one release is handled")

    def test_plain_text_rules_are_unchanged(self):
        self.remapper.add_mapping('f13', '', action='text', value='Hi!')
        self.remapper.down(F13)
        self.assertEqual(self.remapper.typed, ['Hi!'])
        self.assertEqual(self.remapper.sent, [])

    def test_shown_with_a_keyboard_in_the_list(self):
        self.remapper.add_mapping('f13', '', action='text', value='xy', as_keys=True)
        self.assertEqual(self.remapper.list_mappings()[0]['display_target'], '⌨ “xy”')

    def test_only_text_rules_can_be_typed_as_keys(self):
        self.remapper.add_mapping('f13', 'a', as_keys=True)
        self.assertFalse(self.remapper.list_mappings()[0]['as_keys'])

    def test_saved_and_loaded(self):
        self.remapper.add_mapping('f13', '', action='text', value='xy', as_keys=True)
        self.remapper.add_mapping('f14', '', action='text', value='z')
        path = Path(tempfile.mkdtemp()) / "config.json"
        self.remapper.save_config(path)
        loaded = FakeRemapper()
        self.assertTrue(loaded.load_config(path))
        self.assertEqual({m['source']: m['as_keys'] for m in loaded.list_mappings()},
                         {'F13': True, 'F14': False})

    def test_older_configs_type_characters_as_before(self):
        path = Path(tempfile.mkdtemp()) / "config.json"
        path.write_text(json.dumps({"version": 8, "mappings": [
            {"source": "F13", "target": "", "action": "text", "value": "xy"}]}),
            encoding='utf-8')
        self.assertTrue(self.remapper.load_config(path))
        self.assertFalse(self.remapper.list_mappings()[0]['as_keys'])

    def test_with_a_key_delay_each_key_is_spaced(self):
        self.remapper._sleep = lambda seconds: None
        self.remapper.apply_settings(kr.Settings(key_delay_ms=10))
        sent = self.typed_by('ab')
        self.remapper.wait_for_sent_keys()
        self.assertEqual(sent, self.press(ord('A')) + self.press(ord('B')))

    def test_accented_letters_use_the_dead_key(self):
        kr.keyboard_layout = SPANISH_LAYOUT
        self.assertEqual(self.typed_by('é'), self.press(0xDE) + self.press(ord('E')))
        self.assertEqual(self.remapper.typed, [])

    def test_shifted_accents_and_capitals(self):
        kr.keyboard_layout = SPANISH_LAYOUT
        self.assertEqual(self.typed_by('Ü'),
                         self.press(0xDE, SHIFT) + self.press(ord('U'), SHIFT))

    def test_caps_lock_flips_the_letter_not_the_accent(self):
        kr.keyboard_layout = SPANISH_LAYOUT
        SPANISH_LAYOUT.caps = True
        self.addCleanup(setattr, SPANISH_LAYOUT, 'caps', False)
        self.assertEqual(self.typed_by('é'), self.press(0xDE) + self.press(ord('E'), SHIFT))

    def test_a_whole_spanish_word(self):
        kr.keyboard_layout = SPANISH_LAYOUT
        self.typed_by('acción')
        self.assertEqual(self.remapper.typed, [], "every letter went as a key")

    def test_no_dead_key_means_a_character(self):
        """US has no dead keys: é is sent as a character, never as ´ e."""
        self.assertEqual(self.typed_by('é'), [])
        self.assertEqual(self.remapper.typed, ['é'])

    def test_altgr_characters_on_spanish(self):
        kr.keyboard_layout = SPANISH_LAYOUT
        self.assertEqual(self.typed_by('@'), self.press(ord('2'), CTRL, ALT))


class TestIsolationTests(unittest.TestCase):

    def test_tests_never_touch_the_real_settings_folder(self):
        self.assertTrue(str(kr.CONFIG_DIR).startswith(TEST_HOME), kr.CONFIG_DIR)
        self.assertTrue(str(kr.LOG_FILE).startswith(TEST_HOME), kr.LOG_FILE)


class BackupTests(unittest.TestCase):
    """Reset and Load replace everything, so they first save a safety copy."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp()) / "backups"
        self.remapper = FakeRemapper()
        self.remapper.add_mapping('pgdn', 'end', hold='pgdn')
        self.remapper.block_key('/')

    def test_backup_holds_the_current_rules(self):
        path = self.remapper.backup_config("reset", self.folder)
        self.assertTrue(path.exists())
        restored = FakeRemapper()
        self.assertTrue(restored.load_config(path))
        self.assertEqual(restored.list_mappings(), self.remapper.list_mappings())
        self.assertEqual(restored.list_blocked_keys(), self.remapper.list_blocked_keys())

    def test_backup_name_says_when_and_why(self):
        path = self.remapper.backup_config("reset", self.folder)
        self.assertRegex(path.name, r"^\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2} before reset\.json$")

    def test_two_backups_in_the_same_second_both_survive(self):
        first = self.remapper.backup_config("load", self.folder)
        second = self.remapper.backup_config("load", self.folder)
        self.assertNotEqual(first, second)
        self.assertTrue(first.exists() and second.exists())

    def test_only_the_newest_backups_are_kept(self):
        for _ in range(kr.BACKUPS_KEPT + 4):
            self.remapper.backup_config("reset", self.folder)
        self.assertEqual(len(list(self.folder.glob("*.json"))), kr.BACKUPS_KEPT)

    def test_reset_after_a_backup_can_be_undone(self):
        """The exact sequence that lost a real setup: reset, then load the backup."""
        backup = self.remapper.backup_config("reset", self.folder)
        rules = self.remapper.list_mappings()
        self.remapper.reset_to_defaults()
        self.assertEqual(self.remapper.list_mappings(), [])

        self.assertTrue(self.remapper.load_config(backup))
        self.assertEqual(self.remapper.list_mappings(), rules)

    def test_unwritable_folder_reports_failure(self):
        blocker = Path(tempfile.mkdtemp()) / "not-a-folder"
        blocker.write_text("x", encoding="utf-8")
        self.assertIsNone(self.remapper.backup_config("reset", blocker))


class LoadValidationTests(unittest.TestCase):
    """A file that isn't a setup must be refused *without* clearing anything."""

    def setUp(self):
        self.remapper = FakeRemapper()
        self.remapper.add_mapping('pgdn', 'end')
        self.remapper.block_key('/')
        self.before = (self.remapper.list_mappings(), self.remapper.list_blocked_keys())
        self.folder = Path(tempfile.mkdtemp())

    def load(self, content):
        path = self.folder / "file.json"
        path.write_text(content, encoding="utf-8")
        return self.remapper.load_config(path)

    def assert_untouched(self):
        self.assertEqual((self.remapper.list_mappings(), self.remapper.list_blocked_keys()),
                         self.before)

    def test_some_other_programs_json_is_refused(self):
        self.assertFalse(self.load('{"theme": "dark", "fontSize": 12}'))
        self.assert_untouched()

    def test_a_json_list_is_refused(self):
        self.assertFalse(self.load('[1, 2, 3]'))
        self.assert_untouched()

    def test_malformed_sections_are_refused(self):
        self.assertFalse(self.load('{"mappings": "oops", "blocked_keys": []}'))
        self.assert_untouched()

    def test_broken_json_is_refused(self):
        self.assertFalse(self.load('{ not json'))
        self.assert_untouched()

    def test_a_deliberately_empty_setup_is_still_accepted(self):
        """An empty setup is a valid choice - it just has to *be* a setup."""
        self.assertTrue(self.load('{"version": 7, "mappings": [], "blocked_keys": []}'))
        self.assertEqual(self.remapper.list_mappings(), [])


class BlocksOnlyTests(unittest.TestCase):
    """
    "Blocked keys only": keep every block working, ignore every remap.

    For people who want the app purely as a key blocker - typically while
    gaming - without deleting the mappings they use the rest of the time.
    """

    def setUp(self):
        self.remapper = FakeRemapper()
        self.remapper.add_mapping('f13', 'a')
        self.remapper.block_key('f14')
        self.remapper.set_copilot(kr.CopilotConfig(enabled=True, mode='keys', value='ralt'))
        self.on()

    def on(self, blocks_only=True):
        self.remapper.apply_settings(kr.Settings(blocks_only=blocks_only))

    def test_blocked_keys_still_work(self):
        self.assertTrue(self.remapper.down(int(kr.VirtualKey.VK_F14)))
        self.assertTrue(self.remapper.up(int(kr.VirtualKey.VK_F14)))

    def test_mappings_are_ignored(self):
        self.assertFalse(self.remapper.down(F13), "the key does its normal job")
        self.assertEqual(self.remapper.sent, [])

    def test_the_mapping_is_kept_not_deleted(self):
        self.assertEqual(len(self.remapper.list_mappings()), 1)

    def test_unticking_brings_mappings_straight_back(self):
        self.on(False)
        self.assertTrue(self.remapper.down(F13))
        self.assertEqual(self.remapper.sent, [(KEY_A, 'down')])

    def test_the_copilot_action_is_ignored_too(self):
        """It replaces a key press, so it counts as remapping."""
        self.remapper.down(LSHIFT)
        self.remapper.down(LWIN)
        self.assertFalse(self.remapper.down(F23))
        self.assertEqual(self.remapper.sent, [])

    def test_launch_and_text_rules_are_ignored(self):
        self.remapper.add_mapping('f15', '', action='launch', value='calc.exe')
        self.remapper.add_mapping('f16', '', action='text', value='.')
        self.assertFalse(self.remapper.down(int(kr.VirtualKey.VK_F15)))
        self.assertFalse(self.remapper.down(int(kr.VirtualKey.VK_F16)))
        self.assertEqual(self.remapper.actions, [])
        self.assertEqual(self.remapper.typed, [])

    def test_dual_role_keys_are_ignored(self):
        self.remapper.add_mapping('capslock', 'escape', hold='ctrl')
        self.assertFalse(self.remapper.down(CAPS))
        self.assertEqual(self.remapper.sent, [])

    def test_the_pause_hotkey_still_works(self):
        self.remapper.apply_settings(kr.Settings(blocks_only=True, toggle_hotkey='ctrl+alt+f12'))
        self.remapper.down(LCTRL)
        self.remapper.down(int(kr.VirtualKey.VK_LMENU))
        self.assertTrue(self.remapper.down(int(kr.VirtualKey.VK_F12)))
        self.assertTrue(self.remapper.paused)

    def test_the_numpad_fix_still_works(self):
        self.remapper.apply_settings(kr.Settings(blocks_only=True, numpad_ignores_shift=True))
        self.remapper.down(LSHIFT, 0x02A)
        self.remapper._handle_key_event(LSHIFT, False, True, 0x22A)      # fake release
        self.assertTrue(self.remapper.down(int(kr.VirtualKey.VK_UP), 0x048))
        self.assertIn((int(kr.VirtualKey.VK_NUMPAD8), 'down'), self.remapper.sent)

    def test_blocks_still_apply_per_app(self):
        self.remapper.block_key('f17', app='game.exe')
        foreground = ['notepad.exe']
        self.remapper._foreground_exe = lambda: foreground[0]
        self.assertFalse(self.remapper.down(int(kr.VirtualKey.VK_F17)))
        foreground[0] = 'game.exe'
        self.assertTrue(self.remapper.down(int(kr.VirtualKey.VK_F17)))

    # --- when is there anything to do? ------------------------------------

    def test_mappings_alone_are_no_reason_to_start(self):
        plain = FakeRemapper()
        plain.add_mapping('f13', 'a')
        plain.apply_settings(kr.Settings(blocks_only=True))
        self.assertFalse(plain.has_work())

    def test_a_block_is_reason_to_start(self):
        self.assertTrue(self.remapper.has_work())

    def test_off_by_default_and_saved(self):
        self.assertFalse(kr.Settings().blocks_only)
        self.assertFalse(kr.settings_from_dict({}).blocks_only)

        path = Path(tempfile.mkdtemp()) / "blocks.json"
        self.remapper.save_config(path)
        loaded = FakeRemapper()
        loaded.load_config(path)
        self.assertTrue(loaded.settings.blocks_only)


class MouseTargetTests(unittest.TestCase):
    """
    A key can press a mouse button - e.g. Right Shift as a right click.

    Left and right click can be *sent* but never remapped away, so clicking is
    always available to get out of a rule that went wrong.
    """

    LSHIFT, RSHIFT = int(kr.VirtualKey.VK_LSHIFT), int(kr.VirtualKey.VK_RSHIFT)
    LEFT, RIGHT = int(kr.VirtualKey.VK_LBUTTON), int(kr.VirtualKey.VK_RBUTTON)
    MIDDLE, X1 = int(kr.VirtualKey.VK_MBUTTON), int(kr.VirtualKey.VK_XBUTTON1)

    def setUp(self):
        self.remapper = FakeRemapper()

    def test_left_shift_sends_a_left_click(self):
        self.assertTrue(self.remapper.add_mapping('lshift', 'leftclick'))
        self.assertTrue(self.remapper.down(self.LSHIFT))
        self.assertEqual(self.remapper.sent, [(self.LEFT, 'down')])

    def test_holding_the_key_holds_the_button_down(self):
        """What makes dragging work: the button follows the key."""
        self.remapper.add_mapping('rshift', 'rightclick')
        self.remapper.down(self.RSHIFT)
        self.assertEqual(self.remapper.sent, [(self.RIGHT, 'down')])

        self.assertTrue(self.remapper.up(self.RSHIFT))
        self.assertEqual(self.remapper.sent[-1], (self.RIGHT, 'up'))

    def test_side_and_middle_buttons_can_be_sent_too(self):
        self.remapper.add_mapping('f13', 'mouse3')
        self.remapper.add_mapping('f14', 'mouse4')
        self.remapper.down(F13)
        self.remapper.down(int(kr.VirtualKey.VK_F14))
        self.assertEqual(self.remapper.sent, [(self.MIDDLE, 'down'), (self.X1, 'down')])

    def test_a_click_can_be_part_of_a_combination(self):
        self.remapper.add_mapping('f13', 'ctrl+leftclick')
        self.remapper.down(F13)
        self.assertEqual(self.remapper.sent,
                         [(int(kr.VirtualKey.VK_CONTROL), 'down'), (self.LEFT, 'down')])

    def test_a_click_works_as_the_hold_role(self):
        self.assertTrue(self.remapper.add_mapping('capslock', 'escape', hold='leftclick'))

    def test_left_and_right_click_cannot_trigger_a_rule(self):
        self.assertFalse(self.remapper.add_mapping('leftclick', 'a'))
        self.assertFalse(self.remapper.add_mapping('rightclick', 'a'))
        self.assertFalse(self.remapper.add_mapping('ctrl+leftclick', 'a'))

    def test_left_and_right_click_cannot_be_blocked(self):
        self.assertFalse(self.remapper.block_key('leftclick'))
        self.assertFalse(self.remapper.block_key('rightclick'))
        self.assertEqual(self.remapper.list_blocked_keys(), [])

    def test_the_other_buttons_still_trigger_rules(self):
        self.assertTrue(self.remapper.add_mapping('mouse4', 'ctrl+c'))
        self.assertTrue(self.remapper.block_key('mouse3'))

    def test_a_click_target_alone_needs_no_mouse_hook(self):
        """The hook watches for button *presses*; sending needs no hook."""
        self.remapper.add_mapping('lshift', 'leftclick')
        self.assertFalse(self.remapper._needs_mouse_hook)

    def test_names_for_the_buttons(self):
        parse = self.remapper.parse_key_string
        self.assertEqual(parse('leftclick'), parse('mouse1'))
        self.assertEqual(parse('rightclick'), parse('mouse2'))
        self.assertEqual(parse('middleclick'), parse('mouse3'))

    def test_click_rules_survive_a_save(self):
        path = Path(tempfile.mkdtemp()) / "clicks.json"
        self.remapper.add_mapping('lshift', 'leftclick')
        self.remapper.add_mapping('rshift', 'rightclick')
        self.remapper.save_config(path)

        loaded = FakeRemapper()
        self.assertTrue(loaded.load_config(path))
        self.assertEqual(loaded.list_mappings(), self.remapper.list_mappings())


class MouseSendingTests(unittest.TestCase):
    """The real _send_key, with SendInput captured instead of called."""

    def setUp(self):
        self.calls = []
        self.original = kr.user32.SendInput

        def capture(count, events, size):
            # byref() hands over a CArgObject; the structure is behind _obj
            event = events._obj if hasattr(events, '_obj') else events[0]
            self.calls.append((event.type,
                               event.union.mi.dwFlags,
                               event.union.mi.mouseData,
                               event.union.mi.dwExtraInfo))
            return count

        kr.user32.SendInput = capture
        self.addCleanup(self._restore)
        self.remapper = kr.KeyRemapper()

    def _restore(self):
        kr.user32.SendInput = self.original

    def test_left_click_is_a_mouse_event_not_a_keystroke(self):
        self.remapper._send_key(int(kr.VirtualKey.VK_LBUTTON))
        kind, flags, data, marker = self.calls[0]
        self.assertEqual(kind, kr.INPUT_MOUSE)
        self.assertEqual(flags, kr.MOUSEEVENTF_LEFTDOWN)
        self.assertEqual(marker, self.remapper._injection_marker,
                         "tagged as ours, so our own hook ignores it")

    def test_release_sends_the_matching_up_event(self):
        self.remapper._send_key(int(kr.VirtualKey.VK_RBUTTON), key_up=True)
        self.assertEqual(self.calls[0][1], kr.MOUSEEVENTF_RIGHTUP)

    def test_side_buttons_say_which_one(self):
        self.remapper._send_key(int(kr.VirtualKey.VK_XBUTTON1))
        self.remapper._send_key(int(kr.VirtualKey.VK_XBUTTON2))
        self.assertEqual([(flags, data) for _, flags, data, _ in self.calls],
                         [(kr.MOUSEEVENTF_XDOWN, kr.XBUTTON1),
                          (kr.MOUSEEVENTF_XDOWN, kr.XBUTTON2)])

    def test_ordinary_keys_still_go_through_the_keyboard(self):
        self.remapper._send_key(F13)
        self.assertEqual(self.calls[0][0], kr.INPUT_KEYBOARD)


class MappingActionTests(unittest.TestCase):
    """A key can open an app or a website instead of sending keys."""

    def setUp(self):
        self.remapper = FakeRemapper()

    def test_launch_mapping_runs_the_action_and_swallows_the_key(self):
        self.assertTrue(self.remapper.add_mapping(
            'f13', '', action='launch', value='calc.exe'))

        self.assertTrue(self.remapper.down(F13))
        self.assertEqual(self.remapper.actions, [('launch', 'calc.exe')])
        self.assertEqual(self.remapper.sent, [], "nothing is typed")
        self.assertTrue(self.remapper.up(F13), "the release is swallowed too")

    def test_url_mapping(self):
        self.remapper.add_mapping('f13', '', action='url', value='claude.ai')
        self.remapper.down(F13)
        self.assertEqual(self.remapper.actions, [('url', 'claude.ai')])

    def test_launch_needs_a_value(self):
        self.assertFalse(self.remapper.add_mapping('f13', '', action='launch'))

    def test_unknown_action_rejected(self):
        self.assertFalse(self.remapper.add_mapping(
            'f13', '', action='detonate', value='x'))

    def test_hold_roles_do_not_mix_with_launching(self):
        self.assertFalse(self.remapper.add_mapping(
            'capslock', '', hold='ctrl', action='launch', value='calc.exe'))

    def test_held_windows_key_does_not_open_the_start_menu(self):
        self.remapper.add_mapping('win+f13', '', action='launch', value='calc.exe')
        self.remapper.down(LWIN)
        self.remapper.sent.clear()

        self.assertTrue(self.remapper.down(F13))
        self.assertIn((kr.DUMMY_KEY, 'down'), self.remapper.sent)
        self.assertIn((LWIN, 'up'), self.remapper.sent,
                      "the held Win key is released before the app opens")

    def test_disabled_launch_mapping_does_nothing(self):
        self.remapper.add_mapping('f13', '', action='launch', value='calc.exe')
        self.remapper.toggle_mapping('f13')
        self.assertFalse(self.remapper.down(F13))
        self.assertEqual(self.remapper.actions, [])

    def test_per_app_scope_applies_to_actions(self):
        self.remapper.add_mapping('f13', '', app='game.exe',
                                  action='launch', value='calc.exe')
        foreground = ['notepad.exe']
        self.remapper._foreground_exe = lambda: foreground[0]

        self.assertFalse(self.remapper.down(F13))
        self.assertEqual(self.remapper.actions, [])

        foreground[0] = 'game.exe'
        self.assertTrue(self.remapper.down(F13))
        self.assertEqual(self.remapper.actions, [('launch', 'calc.exe')])

    def test_listed_target_describes_the_action(self):
        self.remapper.add_mapping('f13', '', action='launch', value='calc.exe')
        self.remapper.add_mapping('f14', '', action='url', value='claude.ai')
        targets = [m['display_target'] for m in self.remapper.list_mappings()]
        self.assertEqual(targets, ['\u25b6 calc.exe', '\U0001f310 claude.ai'])

    def test_conflict_message_names_the_app(self):
        self.remapper.add_mapping('f13', '', action='launch', value='calc.exe')
        self.assertIn('calc.exe', self.remapper.find_conflict('f13'))

    def test_action_survives_a_config_round_trip(self):
        path = Path(tempfile.mkdtemp()) / "actions.json"
        self.remapper.add_mapping('f13', '', 'open the calculator',
                                  action='launch', value='calc.exe')
        self.remapper.add_mapping('f14', '', action='url', value='claude.ai')
        self.remapper.save_config(path)

        loaded = FakeRemapper()
        self.assertTrue(loaded.load_config(path))
        self.assertEqual(loaded.list_mappings(), self.remapper.list_mappings())

    def test_protocol_uri_is_opened_by_the_shell(self):
        """Packaged apps have no .exe, so they must not go through the shell."""
        self.assertTrue(kr.KeyRemapper._URI_SCHEME.match('ms-settings:'))
        self.assertTrue(kr.KeyRemapper._URI_SCHEME.match('shell:AppsFolder\\x'))
        self.assertIsNone(kr.KeyRemapper._URI_SCHEME.match(r'C:\Windows\calc.exe'))
        self.assertIsNone(kr.KeyRemapper._URI_SCHEME.match('calc.exe'))

    def test_shipped_app_presets_are_usable(self):
        for name, command in kr.COMMON_APPS:
            self.assertTrue(name and command, name)

    def test_shipped_target_presets_all_parse(self):
        for group, items in kr.COMMON_TARGETS:
            for label, value in items:
                with self.subTest(group=group, label=label):
                    self.remapper.parse_key_string(value)


class ConfigTests(unittest.TestCase):

    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "config.json"

    def test_round_trip_preserves_everything(self):
        original = FakeRemapper()
        original.add_mapping('capslock', 'escape', 'vim', hold='ctrl')
        original.add_mapping('f1', 'ctrl+s', app='notepad.exe')
        original.block_key('/', 'no chat', app='game.exe')
        original.set_copilot(kr.CopilotConfig(enabled=True, mode='keys', value='ralt'))
        original.apply_settings(kr.Settings(toggle_hotkey='ctrl+alt+f12', tap_timeout_ms=180))
        self.assertTrue(original.save_config(self.path))

        loaded = FakeRemapper()
        self.assertTrue(loaded.load_config(self.path))

        self.assertEqual(loaded.list_mappings(), original.list_mappings())
        self.assertEqual(loaded.list_blocked_keys(), original.list_blocked_keys())
        self.assertEqual(loaded.copilot, original.copilot)
        self.assertEqual(loaded.settings, original.settings)

    def test_every_field_of_every_feature_survives_a_save(self):
        """Guards against a new option being added to the engine but not the file."""
        original = FakeRemapper()
        original.add_mapping('capslock', 'escape', 'vim style', hold='ctrl')
        original.add_mapping('f1', 'ctrl+s', 'quick save', app=r'C:\Games\Game.EXE')
        original.add_mapping('mouse4', 'ctrl+c', 'copy button')
        original.add_mapping('ctrl+shift+a', 'f13', 'combo')
        original.add_mapping('f2', 'a', 'disabled one')
        original.toggle_mapping('f2')
        original.add_mapping('f3', 'ctrl+z', 'shared', app='Krita.exe, blender.exe')
        original.block_key('/', 'no chat', app='game.exe')
        original.block_key('win+d', 'no desktop')
        original.set_copilot(kr.CopilotConfig(
            enabled=True, modifiers=('ctrl',), key=F23,
            mode='launch', value=r'C:\Windows\notepad.exe', description='my copilot'
        ))
        original.apply_settings(kr.Settings(
            toggle_hotkey='ctrl+alt+f12', tap_timeout_ms=175,
            run_at_startup=True, start_minimized=True, start_on_launch=True,
            key_delay_ms=20,
        ))
        self.assertTrue(original.save_config(self.path))

        raw = json.loads(self.path.read_text(encoding='utf-8'))

        # Every mapping field is on disk
        capslock = next(m for m in raw['mappings'] if m['source'] == 'CAPS')
        self.assertEqual(capslock['hold'], 'CTRL')
        game = next(m for m in raw['mappings'] if m['source'] == 'F1')
        self.assertEqual(game['app'], 'game.exe', "app names are normalised before saving")
        shared = next(m for m in raw['mappings'] if m['source'] == 'F3')
        self.assertEqual(shared['app'], 'blender.exe, krita.exe')
        mouse = next(m for m in raw['mappings'] if m['source'] == 'MOUSE4')
        self.assertEqual(mouse['target'], 'CTRL+C')
        self.assertFalse(next(m for m in raw['mappings'] if m['source'] == 'F2')['enabled'])

        # Blocked keys keep their scope
        self.assertEqual(
            {b['key']: b['app'] for b in raw['blocked_keys']},
            {'/': 'game.exe', 'LWIN+D': ''},
        )

        # Copilot and settings sections are complete
        self.assertEqual(raw['copilot'], {
            'enabled': True, 'modifiers': ['ctrl'], 'key': 'f23',
            'mode': 'launch', 'value': r'C:\Windows\notepad.exe',
            'description': 'my copilot',
        })
        self.assertEqual(raw['settings'], {
            'toggle_hotkey': 'ctrl+alt+f12', 'tap_timeout_ms': 175,
            'run_at_startup': True, 'start_minimized': True, 'start_on_launch': True,
            'type_text_enabled': True, 'numpad_ignores_shift': False,
            'blocks_only': False, 'key_delay_ms': 20,
        })

        # And it all comes back
        loaded = FakeRemapper()
        self.assertTrue(loaded.load_config(self.path))
        self.assertEqual(loaded.list_mappings(), original.list_mappings())
        self.assertEqual(loaded.list_blocked_keys(), original.list_blocked_keys())
        self.assertEqual(loaded.copilot, original.copilot)
        self.assertEqual(loaded.settings, original.settings)
        self.assertEqual(loaded._toggle_signature, original._toggle_signature)
        self.assertEqual(loaded._needs_mouse_hook, original._needs_mouse_hook)
        self.assertEqual(loaded._has_app_rules, original._has_app_rules)

    def test_saved_dataclass_fields_are_all_serialised(self):
        """If someone adds a field to Settings, this fails until save_config knows."""
        import dataclasses
        remapper = FakeRemapper()
        remapper.save_config(self.path)
        raw = json.loads(self.path.read_text(encoding='utf-8'))

        self.assertEqual(
            set(raw['settings']),
            {f.name for f in dataclasses.fields(kr.Settings)},
        )
        self.assertEqual(
            set(raw['copilot']),
            {f.name for f in dataclasses.fields(kr.CopilotConfig)},
        )
        mapping_fields = {f.name for f in dataclasses.fields(kr.KeyMapping)}
        saved_mapping_keys = {'source', 'target', 'action', 'value', 'as_keys', 'hold', 'app',
                              'enabled', 'description'}
        self.assertEqual(
            mapping_fields - {'source_keys', 'target_keys', 'hold_keys'},
            saved_mapping_keys - {'source', 'target', 'hold'},
        )

    def test_disabled_rules_stay_disabled(self):
        original = FakeRemapper()
        original.add_mapping('f13', 'a')
        original.toggle_mapping('f13')
        original.save_config(self.path)

        loaded = FakeRemapper()
        loaded.load_config(self.path)
        self.assertFalse(loaded.list_mappings()[0]['enabled'])

    def test_missing_file_is_not_an_error(self):
        self.assertFalse(FakeRemapper().load_config(self.path / "nope.json"))

    def test_corrupt_file_is_handled(self):
        self.path.write_text("{ not json", encoding='utf-8')
        self.assertFalse(FakeRemapper().load_config(self.path))

    def test_v2_config_without_new_sections_still_loads(self):
        self.path.write_text(json.dumps({
            "mappings": [{"source": "CAPSLOCK", "target": "ESCAPE", "enabled": True}],
            "blocked_keys": [{"key": "/", "enabled": True}],
        }), encoding='utf-8')

        loaded = FakeRemapper()
        self.assertTrue(loaded.load_config(self.path))
        self.assertEqual(len(loaded.list_mappings()), 1)
        self.assertFalse(loaded.copilot.enabled)
        self.assertEqual(loaded.settings, kr.Settings())

    def test_settings_tap_timeout_is_clamped(self):
        self.assertEqual(kr.settings_from_dict({"tap_timeout_ms": 99999}).tap_timeout_ms, 2000)
        self.assertEqual(kr.settings_from_dict({"tap_timeout_ms": "junk"}).tap_timeout_ms, 250)

    def test_copilot_key_accepts_name_or_code(self):
        self.assertEqual(kr.copilot_from_dict({"key": "f23"}).key, F23)
        self.assertEqual(kr.copilot_from_dict({"key": F23}).key, F23)
        self.assertEqual(kr.copilot_from_dict({"key": None}).key, kr.DEFAULT_COPILOT_KEY)


class SingleInstanceTests(unittest.TestCase):
    """Only one copy may run - a second one hands over instead of hooking too."""

    def setUp(self):
        # A private namespace, so these never collide with a copy of the app
        # the developer happens to have running on this machine
        self.scope = f"KeyRemapperTest_{os.getpid()}_{id(self)}"
        self.owner = self.instance()
        self.addCleanup(self.owner.release)

    def instance(self) -> kr.SingleInstance:
        made = kr.SingleInstance(scope=self.scope)
        self.addCleanup(made.release)
        return made

    def test_first_copy_wins(self):
        self.assertTrue(self.owner.acquire())

    def test_second_copy_is_turned_away(self):
        self.owner.acquire()
        self.assertFalse(self.instance().acquire())

    def test_second_copy_wakes_the_first(self):
        self.owner.acquire()
        woken = threading.Event()
        self.owner.listen(woken.set)

        other = self.instance()
        other.acquire()
        self.assertTrue(other.signal_existing())
        self.assertTrue(woken.wait(timeout=5.0), "the running copy must be told")

    def test_the_signal_can_fire_more_than_once(self):
        """The event auto-resets, so every later launch reopens the window."""
        self.owner.acquire()
        count = []
        ready = threading.Event()

        def woken():
            count.append(1)
            ready.set()

        self.owner.listen(woken)
        for _ in range(3):
            ready.clear()
            other = self.instance()
            other.acquire()
            other.signal_existing()
            self.assertTrue(ready.wait(timeout=5.0))
            other.release()
        self.assertEqual(len(count), 3)

    def test_a_rejected_copy_does_not_keep_the_mutex_alive(self):
        self.owner.acquire()
        rejected = self.instance()
        rejected.acquire()
        rejected.release()

        self.owner.release()
        self.assertTrue(self.instance().acquire(),
                        "once the owner exits, the next launch takes over")

    def test_signalling_nobody_is_not_an_error(self):
        self.owner.acquire()
        self.assertFalse(self.owner.signal_existing())

    def test_release_is_safe_to_repeat(self):
        self.owner.acquire()
        self.owner.release()
        self.owner.release()


if __name__ == '__main__':
    unittest.main(verbosity=2)
