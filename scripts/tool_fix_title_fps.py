"""Window title shows the frames that reach the screen when frame generation is on (2026-11-29).

The title's FPS figure is Dolphin's count of the game's own frames, so it stayed near 60 with
Frame rate 120-240 and players read that as "frame generation does nothing" (issue 7). The
present hook already receives both counters: present_count counts every present, in-between
frames included, and goes up by two per game frame without frame generation, so
presents - frames is what reached the screen. When that is clearly above the game's rate the
title reads "<title> | 240 FPS (game 59.9)"; otherwise it is unchanged.
"""

STATE_OLD = "bool s_show_fps_in_title = true;\n"
STATE_NEW = STATE_OLD + ("// Latest counters from the present hook, for the title (tool_fix_title_fps.py).\n"
                         "std::atomic<std::uint64_t> s_title_present_count{0};\n"
                         "std::atomic<std::uint64_t> s_title_frame_count{0};\n")

HOOK_OLD = """        m_impl->automation_state.present_count.store(info.present_count,
                                                     std::memory_order_relaxed);
"""
HOOK_NEW = HOOK_OLD + """        s_title_present_count.store(info.present_count, std::memory_order_relaxed);
        s_title_frame_count.store(info.frame_count, std::memory_order_relaxed);
"""

TITLE_OLD = """  if (s_show_fps_in_title &&
      s_platform->GetWindowSystemInfo().type != WindowSystemType::Headless)
    title = FormatWindowTitle(
        title, Core::System::GetInstance().GetPerfMetrics().GetFPS());
"""
TITLE_NEW = """  if (s_show_fps_in_title &&
      s_platform->GetWindowSystemInfo().type != WindowSystemType::Headless) {
    // Frames that reached the screen since the last title update (about once a second):
    // every present minus the one extra per game frame that is not a new picture.
    static std::uint64_t last_presents = 0, last_frames = 0;
    static std::chrono::steady_clock::time_point last_time{};
    static double shown = 0.0, game = 0.0;
    const auto now = std::chrono::steady_clock::now();
    const std::uint64_t presents = s_title_present_count.load(std::memory_order_relaxed);
    const std::uint64_t frames = s_title_frame_count.load(std::memory_order_relaxed);
    const double seconds = std::chrono::duration<double>(now - last_time).count();
    if (seconds >= 0.5) {
      if (last_time != std::chrono::steady_clock::time_point{} && seconds < 5.0 &&
          presents >= last_presents && frames >= last_frames) {
        game = static_cast<double>(frames - last_frames) / seconds;
        shown = static_cast<double>(presents - last_presents) / seconds - game;
      } else {
        shown = game = 0.0;
      }
      last_presents = presents;
      last_frames = frames;
      last_time = now;
    }
    if (shown > game * 1.3 && game > 1.0)
      title = fmt::format("{} | {:.0f} FPS (game {:.1f})", title, shown, game);
    else
      title = FormatWindowTitle(
          title, Core::System::GetInstance().GetPerfMetrics().GetFPS());
  }
"""


def apply(replace, runtime):
    source = runtime / "src/runtime/dolphin_runtime.cpp"
    replace(source, STATE_OLD, STATE_NEW)
    replace(source, HOOK_OLD, HOOK_NEW)
    replace(source, TITLE_OLD, TITLE_NEW)
