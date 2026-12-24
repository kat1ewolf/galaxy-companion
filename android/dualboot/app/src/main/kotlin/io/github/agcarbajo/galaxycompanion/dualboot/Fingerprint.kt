package io.github.agcarbajo.galaxycompanion.dualboot

import android.content.Context

/**
 * This tablet's fingerprint optical data (egoptbds.dat), for Linux.
 *
 * One UI keeps the unit's own copy under encrypted /data, where Linux cannot
 * read it, so Linux ships a generic one from another S9+.  This copies
 * Android's into the inbox of Linux's gts9p-fingerprint-calibration
 * (/var/lib/gts9p-fingerprint/inbox), which Linux imports at its next boot;
 * that also clears Galaxy Companion's warning there.  Done once
 * automatically (remembered by the file's hash), again on request, and the
 * file can be copied to internal storage for keeping, even without Linux.
 */
object Fingerprint {
    const val NAME = "egoptbds.dat"
    private val SOURCES = listOf("/data/vendor/biometrics/meta/$NAME", "/mnt/vendor/efs/biometrics/meta/$NAME")
    private const val LINUX_DIR = "var/lib/gts9p-fingerprint"
    const val STORAGE = "/storage/emulated/0/$NAME"
    private const val KEY_COPIED = "fingerprint_copied_sha"

    data class Status(
        /** Linux's root filesystem was found and mounted. */
        val linuxFound: Boolean,
        /** Where Android keeps it; null when this unit has none. */
        val androidPath: String?,
        val androidSha: String?,
        /** Linux's own report: generic, android, file, efs; null without Linux or before it ran. */
        val linuxSource: String?,
        /** Copied to Linux and waiting for its next boot. */
        val pending: Boolean,
        /** The hash last copied to Linux, from this app. */
        val copiedSha: String?,
    ) {
        val copied: Boolean get() = androidSha != null && copiedSha == androidSha
    }

    private fun quote(value: String) = "'" + value.replace("'", "'\\''") + "'"

    /** The first copy Android has, as "path sha256", or null. */
    private fun locate(): Pair<String, String>? {
        val found = Root.run(
            "for f in ${SOURCES.joinToString(" ") { quote(it) }} \$(find /data/vendor/biometrics -name '$NAME' 2>/dev/null); do",
            "  if [ -s \"\$f\" ]; then sha256sum \"\$f\" | { read sum _; echo \"\$sum \$f\"; }; exit 0; fi",
            "done",
        ).output.lineSequence().lastOrNull { it.matches(Regex("[0-9a-f]{64} /.+")) } ?: return null
        val (sha, path) = found.split(" ", limit = 2)
        return path to sha
    }

    fun status(context: Context, linuxFound: Boolean): Status {
        val android = locate()
        var source: String? = null
        var pending = false
        if (linuxFound) {
            val dir = "${BootSets.LINUX_MOUNT}/$LINUX_DIR"
            val out = Root.run(
                "cat ${quote("$dir/status.json")} 2>/dev/null | tr -d '\\n' || :",
                "echo",
                "[ -f ${quote("$dir/inbox/$NAME")} ] && echo pending || :",
            ).output
            source = Regex("\"source\"\\s*:\\s*\"([a-z]+)\"").find(out)?.groupValues?.get(1)
            pending = out.lineSequence().any { it.trim() == "pending" }
        }
        return Status(linuxFound, android?.first, android?.second, source, pending,
            prefs(context).getString(KEY_COPIED, null))
    }

    private fun prefs(context: Context) = context.getSharedPreferences("fingerprint", 0)

    /**
     * Copies Android's file into Linux's inbox.
     *
     * Linux's root is mounted read-only by [BootSets.mountLinuxRoot] and made
     * writable only for the copy, as [BootMaintenance] does.
     */
    fun copyToLinux(context: Context): Boolean {
        val (path, sha) = locate() ?: return false
        if (!BootSets.mountLinuxRoot()) return false
        val dir = "${BootSets.LINUX_MOUNT}/$LINUX_DIR"
        val result = Root.run(
            "m=${quote(BootSets.LINUX_MOUNT)}",
            "if grep \" \$m \" /proc/mounts | grep -q noload; then exit 1; fi",
            "mount -o remount,rw \"\$m\"",
            "trap 'sync; mount -o remount,ro \"\$m\"' EXIT",
            "mkdir -p ${quote("$dir/inbox")}",
            "chmod 0755 ${quote(dir)}",
            "cp ${quote(path)} ${quote("$dir/inbox/$NAME.part")}",
            "chown 0:0 ${quote("$dir/inbox/$NAME.part")}",
            "chmod 0600 ${quote("$dir/inbox/$NAME.part")}",
            "mv ${quote("$dir/inbox/$NAME.part")} ${quote("$dir/inbox/$NAME")}",
            "[ \"\$(sha256sum ${quote("$dir/inbox/$NAME")} | cut -d' ' -f1)\" = ${quote(sha)} ]",
            "sync",
        )
        if (result.ok) prefs(context).edit().putString(KEY_COPIED, sha).commit()
        return result.ok
    }

    /** Once per file: copies it to Linux when Linux is there and still uses another one. */
    fun autoCopy(context: Context, status: Status): Boolean {
        if (status.androidSha == null || status.copied || status.pending) return false
        if (!status.linuxFound) return false
        if (status.linuxSource == "android") {
            // Linux already has Android's (copied before this app remembered it).
            prefs(context).edit().putString(KEY_COPIED, status.androidSha).commit()
            return false
        }
        return copyToLinux(context)
    }

    /** To internal storage, for keeping it when Android is replaced. */
    fun copyToStorage(): Boolean {
        val (path, _) = locate() ?: return false
        return Root.run(
            "cp ${quote(path)} ${quote(STORAGE)}",
            "chmod 0664 ${quote(STORAGE)} || :",
            "am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d ${quote("file://$STORAGE")} >/dev/null 2>&1 || :",
        ).ok
    }
}
