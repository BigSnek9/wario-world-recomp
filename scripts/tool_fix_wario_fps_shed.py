"""Frame generation sheds in-between frames while the PC cannot hold full game speed (2026-11-29).

Each in-between frame is a full re-render on the emulation thread (single-core default), so on a
PC without the headroom the chosen multiplier itself slowed the game down (reports: 60 -> 40 FPS
at the 240 setting on an i9-12900K) and nothing ever backed off. Applied after
tool_fix_wario_fps.py, on its code in VideoCommon/BPStructs.cpp.

WarioShedMultiplier() runs once per game frame. Overload means BOTH: at least 40 of the last 60
game frames arrived more than 5 % late, and the emulated speed (Dolphin's one-second average) is
under 97 %. A single stall (loading) fails the first test and a 30 FPS scene at full speed fails
the second, so neither sheds. While overloaded it drops one in-between frame per game frame each
second, down to none (only real frames, the camera-cut path). It restores one step after a quiet
period at full speed (5 s; doubled, up to 2 min, whenever restoring brought the overload back).
The presenter derives its pacing from the interval it is given, so a shed step behaves exactly
like the next lower Frame rate setting. A PC that holds full speed never sheds.

MODERNGEKKO_WARIO_FPS_SHED=0 turns it off. Stats file: shed_steps, shed_frames, shed_now.
MODERNGEKKO_WARIO_FPS_SLOW_MS=<n> (diagnostics) burns n ms per in-between frame, to act out a
slower PC in hidden tests.
"""

INCLUDE_OLD = '#include "VideoCommon/PerfQueryBase.h"\n'
INCLUDE_NEW = '#include "VideoCommon/PerfQueryBase.h"\n#include "VideoCommon/PerformanceMetrics.h"\n'

FIELDS_OLD = "  u64 frames = 0, interpolated = 0, skipped_cut = 0, skipped_nocam = 0, skipped_late = 0;\n"
FIELDS_NEW = FIELDS_OLD + ("  u64 shed_steps = 0, shed_frames = 0;  // tool_fix_wario_fps_shed.py\n"
                           "  int shed_now = 0;\n")

STATS_OLD = '    std::fprintf(file, "rate_scale=%.5f\\nlead_average=%.3f\\nrefresh_period_ns=%lld\\n",\n'
STATS_NEW = ('    std::fprintf(file, "shed_steps=%llu\\nshed_frames=%llu\\nshed_now=%d\\n",\n'
             "                 static_cast<unsigned long long>(s_wfps.shed_steps),\n"
             "                 static_cast<unsigned long long>(s_wfps.shed_frames), s_wfps.shed_now);\n"
             + STATS_OLD)

FUNCTION_OLD = "void WarioFpsOnXfbCopy(u32 dest_addr, u32 copy_width, u32 height, u32 dest_stride,\n"
FUNCTION_NEW = """// The chosen multiplier minus the in-between frames currently shed because the PC cannot hold
// full game speed with them (see scripts/tool_fix_wario_fps_shed.py). Called once per game frame.
static int WarioShedMultiplier(int chosen)
{
  static const bool enabled = [] {
    const char* value = std::getenv("MODERNGEKKO_WARIO_FPS_SHED");
    return !(value && std::strcmp(value, "0") == 0);
  }();
  using Clock = std::chrono::steady_clock;
  static Clock::time_point last{};
  static std::array<u8, 60> late{};
  static size_t index = 0;
  static int late_count = 0;
  static int last_chosen = 0;
  static int since_change = 0;  // game frames since the last step
  static int hold = 300;        // quiet frames needed before restoring a step
  static bool restored = false; // the last step was a restore that has not proven itself yet
  const auto now = Clock::now();
  const double ms = std::chrono::duration<double, std::milli>(now - last).count();
  last = now;
  if (!enabled)
    return chosen;
  if (chosen != last_chosen)
  {
    last_chosen = chosen;
    s_wfps.shed_now = 0;
    since_change = 0;
    hold = 300;
    restored = false;
  }
  const u8 is_late = ms > 16.683 * 1.05 && ms < 500.0 ? 1 : 0;
  late_count += is_late - late[index];
  late[index] = is_late;
  index = (index + 1) % late.size();
  ++since_change;
  const double speed = Core::System::GetInstance().GetPerfMetrics().GetSpeed();
  if (late_count >= 40 && speed < 0.97 && since_change >= 60 && s_wfps.shed_now < chosen - 1)
  {
    if (restored)
      hold = std::min(hold * 2, 7200);  // restoring was too early: wait longer next time
    restored = false;
    ++s_wfps.shed_now;
    ++s_wfps.shed_steps;
    since_change = 0;
  }
  else if (s_wfps.shed_now > 0 && late_count <= 3 && speed > 0.995 && since_change >= hold)
  {
    --s_wfps.shed_now;
    restored = true;
    since_change = 0;
  }
  else if (restored && since_change >= 600)
  {
    restored = false;  // held for 10 s: the restore was fine
  }
  return chosen - s_wfps.shed_now;
}

""" + FUNCTION_OLD

CALL_OLD = "  s_wfps.frames++;\n  const WarioCamera current = s_wfps.current;\n"
CALL_NEW = ("  s_wfps.frames++;\n"
            "  const int shed_multiplier = WarioShedMultiplier(\n"
            "      std::clamp(g_wario_fps_multiplier.load(std::memory_order_relaxed), 2, 4));\n"
            "  const WarioCamera current = s_wfps.current;\n")

MULTIPLIER_OLD = ("  const int multiplier = std::clamp(g_wario_fps_multiplier.load(std::memory_order_relaxed), 2, 4);\n"
                  "  const double interval = 1.0 / 59.94 / multiplier;\n")
MULTIPLIER_NEW = ("  const int multiplier = shed_multiplier;\n"
                  "  if (multiplier < 2)\n"
                  "  {\n"
                  "    // Every in-between frame is shed: only the real frames are shown, as on a camera cut.\n"
                  "    s_wfps.shed_frames++;\n"
                  "    return;\n"
                  "  }\n"
                  "  const double interval = 1.0 / 59.94 / multiplier;\n")

SLOW_OLD = "    queue(private_copy());\n"
SLOW_NEW = ("    if (slow_ms > 0.0)\n"
            "    {\n"
            "      // Diagnostics: act out a slower PC (MODERNGEKKO_WARIO_FPS_SLOW_MS).\n"
            "      const auto until = std::chrono::steady_clock::now() +\n"
            "                         std::chrono::duration<double, std::milli>(slow_ms);\n"
            "      while (std::chrono::steady_clock::now() < until)\n"
            "      {\n"
            "      }\n"
            "    }\n"
            "    queue(private_copy());\n")

SLOW_DECL_OLD = "  g_wario_fps_replaying = true;\n  std::vector<u8> tmem_end(s_tex_mem.begin(), s_tex_mem.end());\n"
SLOW_DECL_NEW = ("  static const double slow_ms = [] {\n"
                 "    const char* value = std::getenv(\"MODERNGEKKO_WARIO_FPS_SLOW_MS\");\n"
                 "    return value ? std::atof(value) : 0.0;\n"
                 "  }();\n" + SLOW_DECL_OLD)


def apply(replace, runtime):
    source = runtime / "vendor/dolphin/Source/Core/VideoCommon/BPStructs.cpp"
    replace(source, INCLUDE_OLD, INCLUDE_NEW)
    replace(source, FIELDS_OLD, FIELDS_NEW)
    replace(source, STATS_OLD, STATS_NEW)
    replace(source, FUNCTION_OLD, FUNCTION_NEW)
    replace(source, CALL_OLD, CALL_NEW)
    replace(source, MULTIPLIER_OLD, MULTIPLIER_NEW)
    replace(source, SLOW_DECL_OLD, SLOW_DECL_NEW)
    replace(source, SLOW_OLD, SLOW_NEW)
