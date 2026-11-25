#pragma once
// Forces a written file (and the folder entry naming it) out to the disk.
//
// A file written and closed sits in the system's cache until the kernel
// gets round to it. On the PS5 that can be many seconds, and a jailbroken
// console that crashes or loses power in that time comes back with the
// file as it was before: an achievement unlocked or a save written just
// before that is gone (FRR-PS5 1.0: "achievements sometimes lose progress
// or don't save between boots"). Syncing the file, then its folder after
// a rename, makes the write stick once these return.
#include <filesystem>

#if !defined(_WIN32)
#include <fcntl.h>
#include <unistd.h>
#endif

namespace sfr {
inline bool sync_to_disk(const std::filesystem::path& path) {
#if defined(_WIN32)
    (void)path;
    return true;
#else
    const int fd = ::open(path.c_str(), O_RDONLY);
    if (fd < 0) return false;
    const bool ok = ::fsync(fd) == 0;
    ::close(fd);
    return ok;
#endif
}

// The folder holding `file`: needed after a rename so the new name sticks.
inline bool sync_parent(const std::filesystem::path& file) {
    const auto parent = file.parent_path();
    return sync_to_disk(parent.empty() ? std::filesystem::path(".") : parent);
}
}
