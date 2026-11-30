"""In-game menu: cheaper controller polling while frames are presented (2026-11-29).

OnScreenUI::Finalize runs the menu tick on every presented frame, in-between frames included,
so ReadPads() called XInputGetState for all four slots up to 240 times a second on the thread
that presents (the emulation thread in the single-core default). XInputGetState is known to be
slow for slots with no controller. Applied after tool_fix_wario_menu.py, on its code in
VideoCommon/OnScreenUI.cpp:

- a slot that answered "not connected" is asked again only once a second;
- the pads are read at most every 6 ms; a present inside that window reuses the previous answer.

Menu navigation and the Back button still see the pad at 120 Hz or more.
"""

LOOP_OLD = """  if (!get_state)
    return state;
  for (DWORD pad = 0; pad < 4; ++pad)
  {
    XInputState raw{};
    if (get_state(pad, &raw) != 0)
      continue;
"""
LOOP_NEW = """  if (!get_state)
    return state;
  // Runs on every presented frame (up to 240 a second with frame generation). XInputGetState is
  // slow for empty slots, so those are probed again only once a second, and the pads are read at
  // most every 6 ms: a present inside that window reuses the previous answer.
  using PollClock = std::chrono::steady_clock;
  static PollClock::time_point last_poll{};
  static PollClock::time_point next_probe[4]{};
  static PadState last_state;
  const auto poll_now = PollClock::now();
  if (poll_now - last_poll < std::chrono::milliseconds(6))
    return last_state;
  last_poll = poll_now;
  for (DWORD pad = 0; pad < 4; ++pad)
  {
    if (poll_now < next_probe[pad])
      continue;
    XInputState raw{};
    if (get_state(pad, &raw) != 0)
    {
      next_probe[pad] = poll_now + std::chrono::seconds(1);
      continue;
    }
"""

TAIL_OLD = """    state.buttons |= raw.gamepad.buttons;
    const float lx = raw.gamepad.lx / 32767.0f, ly = raw.gamepad.ly / 32767.0f;
    if (std::abs(lx) > std::abs(state.lx))
      state.lx = lx;
    if (std::abs(ly) > std::abs(state.ly))
      state.ly = ly;
  }
"""
TAIL_NEW = TAIL_OLD + "  last_state = state;\n"


def apply(replace, runtime):
    source = runtime / "vendor/dolphin/Source/Core/VideoCommon/OnScreenUI.cpp"
    replace(source, LOOP_OLD, LOOP_NEW)
    replace(source, TAIL_OLD, TAIL_NEW)
