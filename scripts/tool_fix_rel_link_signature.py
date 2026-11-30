"""Skip REL section rediscovery while the guest's module link state is unchanged (2026-11-29).

In runtime-REL-PC mode ResolveNativeAddress calls RefreshRelSections() for every dispatch that
lands in REL code, and again for the loop-tail check. Each call asked the game module for the
runtime start of every section of all eight RELs (wario_rel_symbol), and each of those walks
OSLink's module queue.

The discovery is a pure function of the module's static tables and of a few guest bytes: the
queue head at 0x800030C8, and per linked module its header (id, next pointer, section count,
section table pointer, version) and section table (runtime/rel_support.c linked_header /
section_start). RelLinkStateUnchanged() records exactly those byte ranges (a superset: every
queue entry, whether or not its id is known) with their bytes at the last discovery, and
compares them with a few memcmp calls. While they are equal the previous result is still exact,
so the discovery is skipped. Nothing is cached across a change: any different byte forces the
full discovery, as before. (An earlier attempt that hashed the module list on every call cost
as much as it saved; this check is a handful of short compares.)

STATICRECOMP_REL_LINK_CHECK=1 (diagnostics) still runs the full discovery every time and reports
when it finds a change the check missed. The shutdown line "[staticrecomp] rel-link" counts
full discoveries, skips and check failures.
"""

HEADER_DECL_OLD = "  void RefreshRelSections();\n"
HEADER_DECL_NEW = ("  void RefreshRelSections();\n"
                   "  bool RelLinkStateUnchanged();\n")

HEADER_MEMBER_OLD = "  std::vector<ActiveRelSection> m_rel_discovery_scratch;  // reused by RefreshRelSections\n"
HEADER_MEMBER_NEW = HEADER_MEMBER_OLD + (
    "  // Guest byte ranges the last REL discovery depended on, with their bytes then\n"
    "  // (RelLinkStateUnchanged).\n"
    "  struct RelLinkRange\n"
    "  {\n"
    "    u32 offset;    // into guest RAM\n"
    "    u32 size;\n"
    "    u32 position;  // into m_rel_link_bytes\n"
    "  };\n"
    "  std::vector<RelLinkRange> m_rel_link_ranges;\n"
    "  std::vector<u8> m_rel_link_bytes;\n"
    "  u64 m_rel_link_full = 0;\n"
    "  u64 m_rel_link_skipped = 0;\n"
    "  u64 m_rel_link_check_failures = 0;\n")

FUNCTION_OLD = """void StaticRecompCore::RefreshRelSections()
{
  if (!m_module || m_module->num_rel_modules == 0 || !m_guest.ram || m_guest.ram_size < 0x40)
    return;

  std::vector<ActiveRelSection>& discovered = m_rel_discovery_scratch;
"""
FUNCTION_NEW = """// True while every guest byte the runtime-PC discovery reads is the same as at the last
// discovery: OSLink's queue head and, per queue entry, the module header (id, next pointer,
// section count, section table pointer, version) and its section table - the reads of
// linked_header and section_start in the game module's rel_support.c, for every entry. The walk
// itself depends only on those bytes, so comparing the recorded ranges is exact.
bool StaticRecompCore::RelLinkStateUnchanged()
{
  const u8* const ram = m_guest.ram;
  bool same = !m_rel_link_ranges.empty();
  for (const RelLinkRange& range : m_rel_link_ranges)
  {
    if (std::memcmp(ram + range.offset, m_rel_link_bytes.data() + range.position, range.size) != 0)
    {
      same = false;
      break;
    }
  }
  if (same)
    return true;

  // Changed (or first use): walk the queue again and record what it reads.
  m_rel_link_ranges.clear();
  m_rel_link_bytes.clear();
  const u32 ram_size = m_guest.ram_size;
  const auto record = [&](u32 address, u32 size) {
    if (address < 0x80000000u)
      return false;
    const u32 offset = address - 0x80000000u;
    if (size > ram_size || offset > ram_size - size)
      return false;  // reads there return 0 whatever RAM holds
    m_rel_link_ranges.push_back({offset, size, static_cast<u32>(m_rel_link_bytes.size())});
    m_rel_link_bytes.insert(m_rel_link_bytes.end(), ram + offset, ram + offset + size);
    return true;
  };
  const auto read = [&](u32 address) -> u32 {
    if (address < 0x80000000u)
      return 0;
    const u32 offset = address - 0x80000000u;
    if (ram_size < 4 || offset > ram_size - 4)
      return 0;
    return ReadGuestBE32(ram + offset);
  };
  record(0x800030C8u, 4);
  u32 header = read(0x800030C8u);
  for (u32 count = 0; header && count < 32; ++count)
  {
    if ((header & 3u) || header < 0x80000000u || header - 0x80000000u > ram_size - 0x40)
      break;
    record(header, 0x20);
    const u32 sections = std::min(read(header + 12), 64u);
    const u32 table = read(header + 16);
    if (sections != 0 && !record(table, sections * 8))
    {
      for (u32 i = 0; i < sections * 2; ++i)
        record(table + i * 4, 4);
    }
    header = read(header + 4);
  }
  return false;
}

void StaticRecompCore::RefreshRelSections()
{
  if (!m_module || m_module->num_rel_modules == 0 || !m_guest.ram || m_guest.ram_size < 0x40)
    return;

  static const bool check_link = [] {
    const char* value = std::getenv("STATICRECOMP_REL_LINK_CHECK");
    return value && *value && *value != '0';
  }();
  const bool link_unchanged = m_runtime_rel_pc && RelLinkStateUnchanged();
  if (link_unchanged)
  {
    ++m_rel_link_skipped;
    if (!check_link)
      return;
  }
  else
  {
    ++m_rel_link_full;
  }

  std::vector<ActiveRelSection>& discovered = m_rel_discovery_scratch;
"""

CHANGED_OLD = """  if (!changed)
    return;
  m_active_rel_sections.swap(discovered);
"""
CHANGED_NEW = """  if (link_unchanged && changed)
  {
    if (++m_rel_link_check_failures <= 20)
      std::fprintf(stderr, "[staticrecomp] REL link check missed a change (pc=%08x)\\n", m_guest.pc);
  }
  if (!changed)
    return;
  m_active_rel_sections.swap(discovered);
"""

INCLUDE_OLD = "#include <algorithm>\n#include <cstdio>\n\nnamespace\n{\nu32 ReadGuestBE32(const u8* bytes)"
INCLUDE_NEW = ("#include <algorithm>\n#include <cstdio>\n#include <cstdlib>\n#include <cstring>\n\n"
               "namespace\n{\nu32 ReadGuestBE32(const u8* bytes)")

LOAD_OLD = "  m_active_rel_sections.clear();\n  m_rel_mapping_generation = 0;\n"
LOAD_NEW = "  m_active_rel_sections.clear();\n  m_rel_link_ranges.clear();\n  m_rel_mapping_generation = 0;\n"

SHUTDOWN_OLD = """               (unsigned long long)m_hook_native_spr_instructions,
               (unsigned long long)m_spr_check_mismatches);
"""
SHUTDOWN_NEW = SHUTDOWN_OLD + """  std::fprintf(stderr, "[staticrecomp] rel-link: full=%llu skipped=%llu check_failures=%llu\\n",
               (unsigned long long)m_rel_link_full, (unsigned long long)m_rel_link_skipped,
               (unsigned long long)m_rel_link_check_failures);
"""


def apply(replace, core_dir):
    replace(core_dir / "StaticRecompCore.h", HEADER_DECL_OLD, HEADER_DECL_NEW)
    replace(core_dir / "StaticRecompCore.h", HEADER_MEMBER_OLD, HEADER_MEMBER_NEW)
    replace(core_dir / "StaticRecompCore_SMC.cpp", INCLUDE_OLD, INCLUDE_NEW)
    replace(core_dir / "StaticRecompCore_SMC.cpp", FUNCTION_OLD, FUNCTION_NEW)
    replace(core_dir / "StaticRecompCore_SMC.cpp", CHANGED_OLD, CHANGED_NEW)
    replace(core_dir / "StaticRecompCore.cpp", LOAD_OLD, LOAD_NEW)
    replace(core_dir / "StaticRecompCore.cpp", SHUTDOWN_OLD, SHUTDOWN_NEW)
