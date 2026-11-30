package pl.kondar.mp3duplicatefinder

import android.content.Context
import android.net.Uri
import org.json.JSONObject
import com.mpatric.mp3agic.Mp3File
import com.mpatric.mp3agic.ID3v24Tag
import java.io.File
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

internal object OnlineTags {
    data class Match(val title: String, val artist: String, val album: String)
    fun bestMatch(response: JSONObject): Match? {
        val results = response.optJSONArray("results") ?: return null
        val candidates = (0 until results.length()).mapNotNull { results.optJSONObject(it) }.sortedByDescending { it.optDouble("score",0.0) }
        for (result in candidates) {
            if (result.optDouble("score",0.0) < 0.8) break
            val records = result.optJSONArray("recordings") ?: continue
            if (records.length() != 1) continue
            val rec = records.optJSONObject(0) ?: continue
            val artists = rec.optJSONArray("artists")
            val artist = if (artists == null) "" else (0 until artists.length()).mapNotNull { artists.optJSONObject(it)?.optString("name") }.joinToString(" / ")
            val groups = rec.optJSONArray("releasegroups")
            val album = if (groups?.length() == 1) groups.optJSONObject(0)?.optString("title").orEmpty() else ""
            val title = rec.optString("title")
            if (title.isNotBlank()) return Match(title,artist,album)
        }
        return null
    }
    suspend fun saveMissing(context: Context, uri: Uri, match: Match): Boolean {
        val original = File.createTempFile("original-", ".mp3", context.cacheDir)
        val staged = File.createTempFile("tagged-", ".mp3", context.cacheDir)
        var keepBackup = false
        try {
            context.contentResolver.openInputStream(uri)!!.use { input -> original.outputStream().use { input.copyTo(it) } }
            val mp3 = Mp3File(original.absolutePath)
            val tag = mp3.id3v2Tag ?: ID3v24Tag()
            val legacy = mp3.id3v1Tag
            var changed = false
            if (tag.title.isNullOrBlank() && legacy?.title.isNullOrBlank() && match.title.isNotBlank()) { tag.title = match.title; changed = true }
            if (tag.artist.isNullOrBlank() && legacy?.artist.isNullOrBlank() && match.artist.isNotBlank()) { tag.artist = match.artist; changed = true }
            if (tag.album.isNullOrBlank() && legacy?.album.isNullOrBlank() && match.album.isNotBlank()) { tag.album = match.album; changed = true }
            if (!changed) return false
            if (!mp3.hasId3v2Tag() && legacy != null) {
                tag.title = tag.title ?: legacy.title
                tag.artist = tag.artist ?: legacy.artist
                tag.album = tag.album ?: legacy.album
                tag.year = legacy.year
                tag.track = legacy.track
                tag.comment = legacy.comment
                tag.genre = legacy.genre
            }
            mp3.id3v2Tag = tag
            staged.delete()
            mp3.save(staged.absolutePath)
            Mp3File(staged.absolutePath)
            currentCoroutineContext().ensureActive()
            // Keep original bytes until the provider write succeeds; restore on failure.
            keepBackup = true
            try {
                context.contentResolver.openOutputStream(uri,"wt")!!.use { out -> staged.inputStream().use { it.copyTo(out) } }
                keepBackup = false
            } catch (e: Exception) {
                context.contentResolver.openOutputStream(uri,"wt")!!.use { out -> original.inputStream().use { it.copyTo(out) } }
                keepBackup = false
                throw e
            }
            return true
        } finally {
            if (!keepBackup) original.delete()
            staged.delete()
        }
    }
}
