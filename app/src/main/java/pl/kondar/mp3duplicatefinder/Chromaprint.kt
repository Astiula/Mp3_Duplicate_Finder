package pl.kondar.mp3duplicatefinder

import android.content.Context
import android.net.Uri
import android.media.MediaExtractor
import android.media.MediaCodec
import android.media.MediaFormat
import android.media.AudioFormat
import java.nio.ByteOrder
import java.net.URL
import java.net.URLEncoder
import javax.net.ssl.HttpsURLConnection
import org.json.JSONObject
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

internal object Chromaprint {
    init { System.loadLibrary("finder_chromaprint") }
    private external fun create(rate: Int, channels: Int): Long
    private external fun feed(handle: Long, samples: ShortArray): Boolean
    private external fun finish(handle: Long): String?
    private external fun destroy(handle: Long)
    data class Fingerprint(val duration: Int, val value: String)
    suspend fun calculate(context: Context, uri: Uri): Fingerprint {
        val extractor = MediaExtractor()
        var decoder: MediaCodec? = null
        var handle = 0L
        try {
            extractor.setDataSource(context, uri, null)
            val index = (0 until extractor.trackCount).first { extractor.getTrackFormat(it).getString(MediaFormat.KEY_MIME)?.startsWith("audio/") == true }
            extractor.selectTrack(index)
            val format = extractor.getTrackFormat(index)
            val duration = (format.getLong(MediaFormat.KEY_DURATION) / 1000000.0).toInt().coerceAtLeast(1)
            val codec = MediaCodec.createDecoderByType(format.getString(MediaFormat.KEY_MIME)!!)
            decoder = codec
            codec.configure(format, null, null, 0)
            codec.start()
            var inputDone = false
            var outputDone = false
            val info = MediaCodec.BufferInfo()
            while (!outputDone) {
                currentCoroutineContext().ensureActive()
                if (!inputDone) {
                    val i = codec.dequeueInputBuffer(10000)
                    if (i >= 0) {
                        val buf = codec.getInputBuffer(i)!!
                        buf.clear()
                        val n = if (extractor.sampleTime >= 120000000L) -1 else extractor.readSampleData(buf,0)
                        if (n < 0) {
                            codec.queueInputBuffer(i,0,0,0,MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                            inputDone = true
                        } else {
                            codec.queueInputBuffer(i,0,n,extractor.sampleTime,0)
                            extractor.advance()
                        }
                    }
                }
                val o = codec.dequeueOutputBuffer(info,10000)
                if (o >= 0) {
                    if (info.size > 0 && info.flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG == 0) {
                        val fmt = codec.outputFormat
                        val encoding = if (fmt.containsKey(MediaFormat.KEY_PCM_ENCODING)) fmt.getInteger(MediaFormat.KEY_PCM_ENCODING) else AudioFormat.ENCODING_PCM_16BIT
                        require(encoding == AudioFormat.ENCODING_PCM_16BIT) { "Unsupported PCM encoding" }
                        if (handle == 0L) {
                            handle = create(fmt.getInteger(MediaFormat.KEY_SAMPLE_RATE),fmt.getInteger(MediaFormat.KEY_CHANNEL_COUNT))
                            check(handle != 0L)
                        }
                        val buf = codec.getOutputBuffer(o)!!
                        buf.position(info.offset)
                        buf.limit(info.offset + info.size)
                        val pcm = buf.slice().order(ByteOrder.LITTLE_ENDIAN).asShortBuffer()
                        val data = ShortArray(pcm.remaining())
                        pcm.get(data)
                        check(feed(handle,data))
                    }
                    outputDone = info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0
                    codec.releaseOutputBuffer(o,false)
                }
            }
            check(handle != 0L)
            return Fingerprint(duration,finish(handle) ?: error("No fingerprint"))
        } finally {
            if (handle != 0L) destroy(handle)
            decoder?.let { runCatching { it.stop() }; it.release() }
            extractor.release()
        }
    }
    fun lookup(key: String, fp: Fingerprint): JSONObject {
        require(key.isNotBlank())
        fun enc(s: String) = URLEncoder.encode(s,"UTF-8")
        val body = "client=" + enc(key) + "&duration=" + fp.duration + "&fingerprint=" + enc(fp.value) + "&meta=recordings+releasegroups"
        val conn = URL("https://api.acoustid.org/v2/lookup").openConnection() as HttpsURLConnection
        try {
            conn.requestMethod = "POST"
            conn.connectTimeout = 15000
            conn.readTimeout = 20000
            conn.doOutput = true
            conn.setRequestProperty("Content-Type","application/x-www-form-urlencoded")
            conn.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
            check(conn.responseCode == 200) { "AcoustID HTTP " + conn.responseCode }
            val response = JSONObject(conn.inputStream.bufferedReader().use { it.readText() })
            check(response.optString("status") == "ok") { "AcoustID lookup failed" }
            return response
        } finally { conn.disconnect() }
    }
}
