package io.github.agcarbajo.galaxycompanion.dualboot

import java.io.BufferedReader
import java.io.InputStreamReader
import java.util.concurrent.TimeUnit

/**
 * A root shell.
 *
 * Commands are written to `su`'s stdin rather than passed as `su -c "..."`.
 * Quoting a command through an argument survives neither shell nesting nor a
 * path with a space in it, and this app's whole job is to run `dd` against
 * block devices: a mangled argument there is not a cosmetic bug.
 */
object Root {

    data class Result(val code: Int, val output: String) {
        val ok: Boolean get() = code == 0
    }

    /** Runs the given lines in one root shell and returns everything it printed. */
    fun run(vararg lines: String): Result = run(0, *lines)

    /**
     * As [run], but gives up after [timeoutSeconds] (0: never).
     *
     * Only for asking whether root works at all: a root manager that never
     * answers (a prompt Android would not show, or one stuck in the manager
     * itself) would otherwise leave the app checking forever.  Commands that
     * write partitions never time out: killing a `dd` halfway is worse than
     * waiting for it.
     */
    fun run(timeoutSeconds: Long, vararg lines: String): Result = try {
        val process = ProcessBuilder("su")
            .redirectErrorStream(true)
            .start()

        var output = ""
        val reader = Thread {
            output = try {
                BufferedReader(InputStreamReader(process.inputStream)).use { it.readText() }
            } catch (e: Exception) {
                ""
            }
        }.apply { isDaemon = true; start() }

        // su reads its stdin only once root is granted, but the lines fit in
        // the pipe's buffer, so writing them never waits for the answer.
        try {
            process.outputStream.bufferedWriter().use { writer ->
                // Stop at the first failure instead of ploughing on: a `dd` that
                // follows a failed check must never run.
                writer.write("set -e\n")
                lines.forEach { writer.write(it + "\n") }
                writer.write("exit 0\n")
            }
        } catch (e: java.io.IOException) {
            // su exited before reading (denied): its exit code says so below.
        }

        val finished = if (timeoutSeconds > 0) process.waitFor(timeoutSeconds, TimeUnit.SECONDS)
        else { process.waitFor(); true }
        if (!finished) {
            process.destroyForcibly()
            Result(TIMED_OUT, "the root manager did not answer within $timeoutSeconds s")
        } else {
            reader.join(2000)
            Result(process.exitValue(), output.trim())
        }
    } catch (e: Exception) {
        Result(-1, e.message ?: "could not open a root shell")
    }

    const val TIMED_OUT = -2
    private const val ASK_SECONDS = 45L

    /**
     * Whether root is actually usable, which is not the same as `su` existing:
     * Magisk answers the request with a denial when the app has been rejected
     * before, and a request that timed out is remembered as a denial.
     */
    @Synchronized
    fun available(): Boolean {
        // Synchronized: the screen, the tile and the boot job may all ask at
        // once, and a root manager prompts for one request at a time.
        if (granted) return true
        val ok = run(ASK_SECONDS, "id -u").let { it.ok && it.output.trim() == "0" }
        // Only the yes is remembered.  A denial is the owner's to reverse, and
        // caching it would leave the app insisting it has no root long after it
        // was granted; a grant, once given, holds for the life of the process.
        if (ok) granted = true
        return ok
    }

    @Volatile
    private var granted = false
}
