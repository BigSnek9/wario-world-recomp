"""Skip the guest's OS idle loop instead of executing it (2026-11-29).

When every game thread is waiting (usually the main thread, for the next retrace), the GameCube
OS spins in SelectThread:

    801A3530  lwz    r0, RunQueueBits   (0x801FDFB8)
    801A3534  cmplwi r0, 0
    801A3538  beq    0x801A3530

with interrupts enabled, until an interrupt handler makes a thread runnable. The static
recompilation executed every spin: a dispatch-site sample of Wonky Circus had a third of all
dispatches at 0x801A3530. Dolphin's JIT skips such loops (CoreTiming::Idle advances to the next
scheduled event), and StaticRecompCore already had the mechanism (Core.StaticRecompIdlePC), but
no address was configured for this game.

The address is now set for GWWE01, and the skip is taken only when the loop would really spin:
the three instruction words are the ones above, MSR.EE is set and RunQueueBits is 0. Then
nothing but an interrupt can end the loop and interrupts arrive at scheduled events, so jumping
to the next event leaves the guest in the state it would have reached by spinning (the loop
head re-reads RunQueueBits when it resumes). Arriving at the address with a thread already
runnable (after an interrupt handler returns) does not skip.

Measured on the public v1.0 build, speed limit off, fixed stretch of frames (9800X3D):
Wonky Circus 1.90x -> 2.56x, arena 1.91x -> 2.52x, Greenhorn 2.71x -> 4.55x, hub 2.21x -> 3.11x.

MODERNGEKKO_WARIO_IDLE_SKIP=0 turns it off; a configured Core.StaticRecompIdlePC still wins.
The shutdown line "[staticrecomp] idle-skip" counts the skips.
"""

HEADER_OLD = "  u32 m_idle_pc = 0;\n"
HEADER_NEW = HEADER_OLD + (
    "  // Guest word that keeps the idle loop at m_idle_pc spinning while it is 0; 0 = skip\n"
    "  // unconditionally (an idle PC from the configuration). scripts/tool_fix_idle_skip.py.\n"
    "  u32 m_idle_condition_address = 0;\n"
    "  u64 m_idle_skips = 0;\n"
    "  bool IdleLoopSpinning();\n")

LOAD_OLD = "  LoadModule();\n  m_idle_pc = Config::Get(Config::MAIN_STATICRECOMP_IDLE_PC);\n"
LOAD_NEW = LOAD_OLD + """  // Wario World (GWWE01 revision 0): the OS idle loop in SelectThread, see IdleLoopSpinning.
  m_idle_condition_address = 0;
  if (m_idle_pc == 0 && m_module && std::strncmp(m_module->game_id, "GWWE01", 6) == 0)
  {
    const char* idle_skip = std::getenv("MODERNGEKKO_WARIO_IDLE_SKIP");
    if (!(idle_skip && std::strcmp(idle_skip, "0") == 0))
    {
      m_idle_pc = 0x801A3530u;
      m_idle_condition_address = 0x801FDFB8u;  // RunQueueBits
    }
  }
"""

FUNCTION_OLD = "void StaticRecompCore::ClearCache()\n{\n"
FUNCTION_NEW = """// True when the idle loop at m_idle_pc would really spin now: it is the loop this was written
// for (lwz r0, RunQueueBits; cmplwi r0, 0; beq -8), interrupts are enabled and no thread is
// runnable. Only an interrupt can end it then, so skipping to the next event is exact.
bool StaticRecompCore::IdleLoopSpinning()
{
  if (m_idle_condition_address == 0)
    return true;
  const u8* const ram = m_guest.ram;
  if (!ram || m_guest.ram_size < 0x01800000u)
    return false;
  const auto word = [ram](u32 address) {
    const u8* bytes = ram + (address - 0x80000000u);
    return (static_cast<u32>(bytes[0]) << 24) | (static_cast<u32>(bytes[1]) << 16) |
           (static_cast<u32>(bytes[2]) << 8) | bytes[3];
  };
  if (word(m_idle_pc) != 0x800D88D8u || word(m_idle_pc + 4) != 0x28000000u ||
      word(m_idle_pc + 8) != 0x4182FFF8u)
  {
    return false;
  }
  if ((m_guest.msr & 0x8000u) == 0 || word(m_idle_condition_address) != 0)
    return false;
  ++m_idle_skips;
  return true;
}

""" + FUNCTION_OLD

RUN_OLD = "          if (m_guest.pc == m_idle_pc && m_idle_pc != 0)\n"
RUN_NEW = "          if (m_guest.pc == m_idle_pc && m_idle_pc != 0 && IdleLoopSpinning())\n"

SHUTDOWN_OLD = "               (unsigned long long)m_rel_link_check_failures);\n"
SHUTDOWN_NEW = SHUTDOWN_OLD + ("  std::fprintf(stderr, \"[staticrecomp] idle-skip: pc=%08x skips=%llu\\n\", m_idle_pc,\n"
                               "               (unsigned long long)m_idle_skips);\n")


def apply(replace, core_dir):
    replace(core_dir / "StaticRecompCore.h", HEADER_OLD, HEADER_NEW)
    replace(core_dir / "StaticRecompCore.cpp", LOAD_OLD, LOAD_NEW)
    replace(core_dir / "StaticRecompCore.cpp", FUNCTION_OLD, FUNCTION_NEW)
    replace(core_dir / "StaticRecompCore_Run.cpp", RUN_OLD, RUN_NEW)
    replace(core_dir / "StaticRecompCore.cpp", SHUTDOWN_OLD, SHUTDOWN_NEW)
