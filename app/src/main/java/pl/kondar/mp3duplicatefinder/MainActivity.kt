package pl.kondar.mp3duplicatefinder

import android.content.Context
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Canvas
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.geometry.CornerRadius
import kotlinx.coroutines.delay
import kotlin.math.sin
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.documentfile.provider.DocumentFile
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.security.MessageDigest
import java.text.DecimalFormat

private data class Track(
    val uri: Uri, val name: String, val path: String, val size: Long,
    val artist: String, val title: String, val album: String, val year: String,
    val genre: String, val trackNumber: String, val bitrate: Long,
    val sha256: String, val duplicate: Boolean = false, val original: Boolean = false
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { FinderApp(this) }
    }
}

@Composable
private fun HeaderEqualizer(active: Boolean, dark: Boolean, completed: Boolean) {
    var phase by remember { mutableFloatStateOf(0f) }
    var flash by remember { mutableStateOf(false) }
    LaunchedEffect(completed) {
        if (completed) {
            flash = true
            delay(1200)
        }
        flash = false
    }
    LaunchedEffect(active) {
        while (true) {
            delay(if (active) 50L else 100L)
            phase = (phase + if (active) 0.19f else 0.17f) % (2f * Math.PI.toFloat())
        }
    }
    Canvas(Modifier.fillMaxWidth().height(28.dp)) {
        val step = minOf(7.dp.toPx(), size.width / 26f)
        val amplitude = if (active) 1f else 0.55f
        for (i in 0 until 25) {
            val envelope = 0.45f + 0.55f * sin(Math.PI * (i + 1) / 26).toFloat()
            val wave = 0.5f + 0.5f * sin(phase + i * 0.65f)
            val h = 3.dp.toPx() + (size.height - 3.dp.toPx()) * envelope * amplitude * wave
            val x = size.width / 2 + (i - 12) * step
            val color = when {
                flash -> if (dark) Color(0xFF48D6B0) else Color(0xFF16A36A)
                dark -> if (i < 12) Color(0xFF58D8F5) else Color(0xFF65AFFF)
                else -> if (i < 12) Color(0xFF0F9DAD) else Color(0xFF168BDB)
            }
            drawRoundRect(color, Offset(x - step * 0.29f, (size.height - h) / 2),
                Size(step * 0.58f, h), CornerRadius(step * 0.29f))
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun FinderApp(context: Context) {
    val prefs = remember { context.getSharedPreferences("finder", Context.MODE_PRIVATE) }
    var folderUri by remember { mutableStateOf(prefs.getString("tree_uri", null)?.let(Uri::parse)) }
    var tracks by remember { mutableStateOf<List<Track>>(emptyList()) }
    var selected by remember { mutableStateOf(setOf<String>()) }
    var scanning by remember { mutableStateOf(false) }
    var progress by remember { mutableFloatStateOf(0f) }
    var status by remember { mutableStateOf(if (folderUri != null) "Gotowy do skanowania" else "Wybierz folder z muzyką, aby rozpocząć") }
    var dark by remember { mutableStateOf(prefs.getBoolean("dark", true)) }
    var showSettings by remember { mutableStateOf(false) }
    var settingsMenu by remember { mutableStateOf(false) }
    var infoDialog by remember { mutableStateOf<String?>(null) }
    var apiKey by remember { mutableStateOf(prefs.getString("acoustid_key", "").orEmpty().ifBlank { "2EJgbwnrJe" }) }
    var query by remember { mutableStateOf("") }
    var resultsScreen by remember { mutableStateOf(false) }
    BackHandler(enabled = resultsScreen) { resultsScreen = false }
    val scope = rememberCoroutineScope()
    var tagJob by remember { mutableStateOf<kotlinx.coroutines.Job?>(null) }
    val folderPicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        if (uri != null) {
            context.contentResolver.takePersistableUriPermission(uri, android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION or android.content.Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
            folderUri = uri
            prefs.edit().putString("tree_uri", uri.toString()).apply()
            status = "Wybrano folder. Możesz rozpocząć skanowanie."
        }
    }
    val csvPicker = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("text/csv")) { uri ->
        if (uri != null) {
            runCatching {
                context.contentResolver.openOutputStream(uri)?.bufferedWriter(Charsets.UTF_8)?.use { out ->
                    out.appendLine("filename;path;title;artist;album;year;genre;track_number;size_bytes;bitrate;sha256;classification")
                    tracks.forEach { t ->
                        val values = listOf(t.name, t.path, t.title, t.artist, t.album, t.year, t.genre, t.trackNumber, t.size.toString(), t.bitrate.toString(), t.sha256,
                            if (!t.duplicate) "BRAK DUPLIKATÓW" else if (t.original) "ORYGINAŁ" else "DUPLIKAT")
                        out.appendLine(values.joinToString(";") { "\"" + it.replace("\"", "\"\"") + "\"" })
                    }
                }
            }.onSuccess { status = "Zapisano CSV: " + uri.lastPathSegment }.onFailure { status = "Błąd eksportu CSV: " + it.message }
        }
    }

    val bg = if (dark) Color(0xFF0B1020) else Color(0xFFF2F5FB)
    val panel = if (dark) Color(0xCC19243A) else Color(0xDDFEFFFF)
    val fg = if (dark) Color(0xFFEAF1FF) else Color(0xFF17243A)
    val muted = if (dark) Color(0xFF9BAAC5) else Color(0xFF66758D)
    val accent = Color(0xFF71C7F2)

    MaterialTheme(colorScheme = if (dark) darkColorScheme(primary = accent, background = bg, surface = panel) else lightColorScheme(primary = Color(0xFF247FAE), background = bg, surface = panel)) {
        Box(Modifier.fillMaxSize().background(Brush.linearGradient(listOf(bg, if (dark) Color(0xFF1C3150) else Color(0xFFE1ECF8))))) {
            Column(Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().padding(horizontal = 16.dp, vertical = 10.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                    Box(Modifier.size(36.dp).background(Brush.linearGradient(listOf(Color(0xFF67D5F5), Color(0xFF6D82E8))), CircleShape), contentAlignment = Alignment.Center) {
                        Icon(Icons.Rounded.GraphicEq, null, tint = Color.White, modifier = Modifier.size(26.dp))
                    }
                    Spacer(Modifier.width(8.dp))
                    Column(Modifier.weight(1f)) {
                        Text("MP3 Duplicate Finder", color = fg, fontWeight = FontWeight.Bold, fontSize = 16.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        Text("GLASSY MODERN  •  ANDROID", color = muted, fontSize = 9.sp, letterSpacing = 0.5.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    IconButton(onClick = { dark = !dark; prefs.edit().putBoolean("dark", dark).apply() }) {
                        Icon(if (dark) Icons.Rounded.LightMode else Icons.Rounded.DarkMode, "Motyw", tint = fg)
                    }
                    Box {
                        IconButton(onClick = { settingsMenu = true }) { Icon(Icons.Rounded.Settings, "Ustawienia", tint = fg) }
                        DropdownMenu(expanded = settingsMenu, onDismissRequest = { settingsMenu = false }) {
                            DropdownMenuItem(text = { Text("Ustawienia") }, onClick = { settingsMenu = false; showSettings = true })
                            DropdownMenuItem(text = { Text("Informacje licencyjne") }, onClick = { settingsMenu = false; infoDialog = "Informacje licencyjne" })
                            DropdownMenuItem(text = { Text("Pomoc") }, onClick = { settingsMenu = false; infoDialog = "Pomoc" })
                        }
                    }
                }
                if (!resultsScreen) {
                HeaderEqualizer(scanning, dark, status.startsWith("Zakończono.") || status.startsWith("Odświeżono dane"))
                Spacer(Modifier.height(8.dp))
                GlassPanel(panel, Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(12.dp)) {
                        Text("Biblioteka muzyczna", color = fg, fontWeight = FontWeight.SemiBold, fontSize = 17.sp)
                        Spacer(Modifier.height(6.dp))
                        Text(folderUri?.lastPathSegment ?: "Nie wybrano folderu", color = muted, maxLines = 1, overflow = TextOverflow.Ellipsis, fontSize = 12.sp)
                        Spacer(Modifier.height(12.dp))
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            PressFeedbackButton(onClick = { folderPicker.launch(folderUri) }, modifier = Modifier.weight(1f)) {
                                Icon(Icons.Rounded.FolderOpen, null); Spacer(Modifier.width(5.dp)); Text("Folder")
                            }
                            PressFeedbackButton(outlined = true, enabled = folderUri != null && !scanning, onClick = {
                                val uri = folderUri
                                if (uri != null) {
                                scanning = true; progress = 0f; status = "Przygotowywanie skanowania…"
                                tracks = emptyList()
                                selected = emptySet()
                                scope.launch {
                                    try {
                                        val result = scanFolder(context, uri) { p, message, scannedTrack ->
                                            progress = p
                                            status = message
                                            if (scannedTrack != null) {
                                                // Add each completed file immediately; duplicate labels are finalized after the scan.
                                                tracks = tracks + scannedTrack
                                            }
                                        }
                                        tracks = result
                                        selected = result.filter { it.duplicate && !it.original }.map { it.uri.toString() }.toSet()
                                        status = "Zakończono. Przeskanowano " + result.size + " plików."
                                    } catch (e: Exception) {
                                        status = "Błąd skanowania: " + (e.message ?: "nieznany błąd")
                                    } finally {
                                        scanning = false
                                    }
                                }
                                }
                            }, modifier = Modifier.weight(1f)) {
                                Icon(Icons.Rounded.Search, null); Spacer(Modifier.width(5.dp)); Text(if (scanning) "Skanuję…" else "Skanuj", maxLines = 1, overflow = TextOverflow.Ellipsis)
                            }
                        }
                        Spacer(Modifier.height(8.dp))
                        Box(Modifier.fillMaxWidth().height(4.dp)) {
                            if (scanning) LinearProgressIndicator(progress = { progress }, modifier = Modifier.fillMaxSize())
                        }
                        Spacer(Modifier.height(4.dp))
                        Box(Modifier.fillMaxWidth().height(36.dp)) {
                            Text(status, color = muted, fontSize = 12.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    StatCard("PLIKI", tracks.size.toString(), panel, fg, muted, Modifier.weight(1f))
                    StatCard("DUPLIKATY", tracks.count { it.duplicate && !it.original }.toString(), panel, fg, muted, Modifier.weight(1f))
                    StatCard("ZAZNACZONE", selected.size.toString(), panel, fg, muted, Modifier.weight(1f))
                }
                Spacer(Modifier.height(10.dp))
                PressFeedbackButton(outlined = true, enabled = tagJob != null || (!scanning && tracks.isNotEmpty()), modifier = Modifier.fillMaxWidth(), onClick = {
                    if (tagJob != null) {
                        tagJob?.cancel()
                        return@PressFeedbackButton
                    }
                    val key = prefs.getString("acoustid_key", "").orEmpty().trim().ifBlank { "2EJgbwnrJe" }
                    if (key.isBlank()) { showSettings = true; return@PressFeedbackButton }
                    val candidates = tracks.filter { it.title.isBlank() || it.artist.isBlank() || it.album.isBlank() }
                    scanning = true
                    tagJob = scope.launch {
                        var updated = 0
                        var errors = 0
                        try {
                            for ((index, track) in candidates.withIndex()) {
                                status = "AcoustID: ${index + 1}/${candidates.size}: ${track.name}"
                                progress = index.toFloat() / candidates.size.coerceAtLeast(1)
                                try {
                                    val match = withContext(Dispatchers.IO) {
                                        val fp = Chromaprint.calculate(context, track.uri)
                                        val result = Chromaprint.lookup(key, fp)
                                        OnlineTags.bestMatch(result)
                                    }
                                    if (match != null) {
                                        val saved = withContext(Dispatchers.IO) { OnlineTags.saveMissing(context, track.uri, match) }
                                        if (saved) updated++
                                    }
                                } catch (e: kotlinx.coroutines.CancellationException) { throw e }
                                catch (e: Exception) { errors++ }
                                delay(400)
                            }
                            folderUri?.let { tree -> tracks = withContext(Dispatchers.IO) { refreshFolderMetadata(context, tree, tracks) } }
                            status = "Uzupełniono: $updated. Błędy: $errors."
                        } catch (e: kotlinx.coroutines.CancellationException) { status = "Zatrzymano uzupełnianie tagów." }
                        finally { scanning = false; tagJob = null }
                    }
                }) {
                    Icon(Icons.Rounded.Language, null)
                    Spacer(Modifier.width(6.dp))
                    Text(if (tagJob != null) "Zatrzymaj uzupełnianie" else "Uzupełnij tagi z internetu")
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    PressFeedbackButton(outlined = true, onClick = { csvPicker.launch("mp3_duplicate_finder.csv") }, enabled = tracks.isNotEmpty(), modifier = Modifier.weight(1f)) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            Icon(Icons.Rounded.FileDownload, null, modifier = Modifier.size(18.dp))
                            Text("Eksport CSV", fontSize = 10.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                    }
                    PressFeedbackButton(outlined = true, onClick = {
                        val tree = folderUri ?: return@PressFeedbackButton
                        scope.launch {
                            val renamed = withContext(Dispatchers.IO) {
                                tracks.map { track ->
                                    val doc = findDocumentByRelativePath(context, tree, track.path)
                                    val updated = doc?.let { renameDocumentToTitle(it, track.title) }
                                    if (updated != null) {
                                        val parentPath = track.path.substringBeforeLast('/', "")
                                        val newName = updated.name ?: track.name
                                        track.copy(uri = updated.uri, name = newName, path = if (parentPath.isBlank()) newName else "$parentPath/$newName")
                                    } else track
                                }
                            }
                            val refreshed = withContext(Dispatchers.IO) {
                                refreshFolderMetadata(context, tree, renamed)
                            }
                            tracks = refreshed
                            val validKeys = refreshed.map { it.uri.toString() }.toSet()
                            selected = selected.intersect(validKeys)
                            status = "Sprawdzono nazwy i odświeżono tagi: " + refreshed.size + " plików."
                        }
                    }, enabled = tracks.isNotEmpty() && !scanning, modifier = Modifier.weight(1f)) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            Icon(Icons.Rounded.DriveFileRenameOutline, null, modifier = Modifier.size(18.dp))
                            Text("Zmień nazwę z tagu", fontSize = 10.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))
                PressFeedbackButton(onClick = { resultsScreen = true }, modifier = Modifier.fillMaxWidth()) {
                    Icon(Icons.Rounded.List, null)
                    Spacer(Modifier.width(8.dp))
                    Text("Wyniki analizy • ${tracks.size} →")
                }
                Spacer(Modifier.weight(1f))
                } else {
                    TextButton(onClick = { resultsScreen = false }) {
                        Icon(Icons.Rounded.ArrowBack, null)
                        Text("Ekran główny")
                    }
                OutlinedTextField(query, { query = it }, modifier = Modifier.fillMaxWidth(), placeholder = { Text("Szukaj utworu lub ścieżki…") }, leadingIcon = { Icon(Icons.Rounded.Search, null) }, singleLine = true)
                Column(Modifier.fillMaxWidth()) {
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        Text("Wyniki analizy", color = fg, fontWeight = FontWeight.SemiBold, fontSize = 15.sp, modifier = Modifier.weight(1f))
                        TextButton(
                            enabled = folderUri != null && tracks.isNotEmpty() && !scanning,
                            onClick = {
                                val tree = folderUri ?: return@TextButton
                                scanning = true
                                status = "Odświeżam nazwy, tagi i sumy kontrolne SHA-256…"
                                scope.launch {
                                    try {
                                        val refreshed = withContext(Dispatchers.IO) {
                                            refreshFolderMetadata(context, tree, tracks)
                                        }
                                        val validKeys = refreshed.map { it.uri.toString() }.toSet()
                                        selected = selected.intersect(validKeys)
                                        tracks = refreshed
                                        status = "Odświeżono dane i ponownie sprawdzono SHA-256 dla " + refreshed.size + " plików."
                                    } catch (e: Exception) {
                                        status = "Błąd odświeżania: " + (e.message ?: "nieznany błąd")
                                    } finally {
                                        scanning = false
                                    }
                                }
                            }
                        ) {
                            Icon(Icons.Rounded.Refresh, "Odśwież", modifier = Modifier.size(18.dp))
                        }
                        TextButton(onClick = { selected = tracks.filter { it.duplicate && !it.original }.map { it.uri.toString() }.toSet() }) { Text("Zaznacz kopie", fontSize = 11.sp, maxLines = 1) }
                    }
                }
                LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    items(tracks.filter { query.isBlank() || it.name.contains(query, true) || it.path.contains(query, true) || it.artist.contains(query, true) }, key = { it.uri.toString() }) { track ->
                        TrackRow(track, selected.contains(track.uri.toString()), panel, fg, muted) {
                            val key = track.uri.toString()
                            selected = if (selected.contains(key)) selected - key else selected + key
                        }
                    }
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    PressFeedbackButton(outlined = true, onClick = { selected = emptySet() }, enabled = selected.isNotEmpty(), modifier = Modifier.weight(1f)) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            Icon(Icons.Rounded.Deselect, null, modifier = Modifier.size(18.dp))
                            Text("Odznacz", fontSize = 10.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                    }
                }
                }
                Text("Android 1.0.0 • analiza SHA-256 (identyczne pliki)", color = muted, fontSize = 10.sp, modifier = Modifier.padding(top = 8.dp))
                Spacer(Modifier.height(4.dp))
                Box(Modifier.fillMaxWidth().height(50.dp)) // Reserved for a future ad banner.
            }
        }
        infoDialog?.let { heading ->
            AlertDialog(onDismissRequest = { infoDialog = null }, title = { Text(heading) }, text = {
                Text(if (heading == "Pomoc")
                    "Wybierz folder muzyczny i kliknij Skanuj. Program wykrywa identyczne pliki MP3 na podstawie SHA-256. Foldery Duplikaty i Duplicate są pomijane. Możesz odświeżyć listę, wyeksportować CSV i zmienić nazwy na podstawie tagów. Android Auto korzysta z wybranego folderu muzycznego."
                else
                    "MP3 Duplicate Finder • Android 1.0.0\nCopyright © 2026 Konrad Astachow (Kondar). Wszelkie prawa zastrzeżone.\n\nKomponenty AndroidX, Jetpack Compose, Media3 i Kotlin Coroutines są udostępniane na odrębnych licencjach Apache 2.0.\nhttps://www.apache.org/licenses/LICENSE-2.0")
            }, confirmButton = { TextButton(onClick = { infoDialog = null }) { Text("Zamknij") } })
        }
        if (showSettings) {
            AlertDialog(onDismissRequest = { showSettings = false }, title = { Text("Ustawienia") }, text = {
                Column {
                    Text("Klucz AcoustID", fontWeight = FontWeight.SemiBold)
                    OutlinedTextField(apiKey, { apiKey = it }, modifier = Modifier.fillMaxWidth(), singleLine = true, placeholder = { Text("Wklej API key") })
                    Spacer(Modifier.height(8.dp))
                    Text("Klucz jest przechowywany lokalnie w prywatnych ustawieniach aplikacji. Nie jest dołączany do APK.", fontSize = 12.sp)
                }
            }, confirmButton = { TextButton(onClick = { prefs.edit().putString("acoustid_key", apiKey.trim()).apply(); showSettings = false }) { Text("Zapisz") } },
                dismissButton = { TextButton(onClick = { showSettings = false }) { Text("Anuluj") } })
        }
    }
}


@Composable
private fun PressFeedbackButton(
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    outlined: Boolean = false,
    onClick: () -> Unit,
    content: @Composable RowScope.() -> Unit
) {
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val pressedColor by animateColorAsState(
        targetValue = if (pressed) Color(0xFF9BE5FF) else if (outlined) Color.Transparent else MaterialTheme.colorScheme.primary,
        label = "button-press-color"
    )
    val contentColor = if (pressed) Color(0xFF10243A) else if (outlined) MaterialTheme.colorScheme.primary else Color.White
    val borderColor = if (pressed) Color(0xFFB8EDFF) else MaterialTheme.colorScheme.primary
    if (outlined) {
        OutlinedButton(
            onClick = onClick,
            modifier = modifier,
            enabled = enabled,
            interactionSource = interaction,
            colors = ButtonDefaults.outlinedButtonColors(
                containerColor = pressedColor,
                contentColor = contentColor,
                disabledContentColor = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.38f)
            ),
            border = BorderStroke(1.dp, borderColor),
            contentPadding = PaddingValues(horizontal = 4.dp, vertical = 6.dp),
            content = content
        )
    } else {
        Button(
            onClick = onClick,
            modifier = modifier,
            enabled = enabled,
            interactionSource = interaction,
            colors = ButtonDefaults.buttonColors(
                containerColor = pressedColor,
                contentColor = contentColor
            ),
            content = content
        )
    }
}

@Composable
private fun GlassPanel(color: Color, modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) {
    Column(modifier.background(color, RoundedCornerShape(22.dp)).border(1.dp, Color.White.copy(alpha = 0.13f), RoundedCornerShape(22.dp)), content = content)
}

@Composable
private fun StatCard(label: String, value: String, panel: Color, fg: Color, muted: Color, modifier: Modifier) {
    GlassPanel(panel, modifier) {
        Column(Modifier.padding(12.dp)) {
            Text(label, color = muted, fontSize = 9.sp, letterSpacing = 1.sp)
            Text(value, color = fg, fontSize = 22.sp, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
private fun TrackRow(track: Track, checked: Boolean, panel: Color, fg: Color, muted: Color, onClick: () -> Unit) {
    Row(Modifier.fillMaxWidth().background(panel, RoundedCornerShape(16.dp)).border(1.dp, Color.White.copy(alpha = .10f), RoundedCornerShape(16.dp)).clickable { onClick() }.padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
        Checkbox(checked, onCheckedChange = { onClick() })
        Column(Modifier.weight(1f)) {
            Text(track.title.ifBlank { track.name }, color = fg, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text("Tag MP3: " + listOf(
                track.title.takeIf { it.isNotBlank() }?.let { "Tytuł: $it" },
                track.artist.takeIf { it.isNotBlank() }?.let { "Wykonawca: $it" },
                track.album.takeIf { it.isNotBlank() }?.let { "Album: $it" },
                track.year.takeIf { it.isNotBlank() }?.let { "Rok: $it" },
                track.genre.takeIf { it.isNotBlank() }?.let { "Gatunek: $it" },
                track.trackNumber.takeIf { it.isNotBlank() }?.let { "Nr: $it" }
            ).filterNotNull().joinToString(" • ").ifBlank { "brak odczytanych tagów" }, color = muted, fontSize = 10.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
            Text(if (!track.duplicate) "BRAK DUPLIKATÓW" else if (track.original) "ORYGINAŁ — grupa duplikatów" else "DUPLIKAT — identyczny plik", color = if (track.duplicate) Color(0xFFFFC56C) else Color(0xFF68CFA7), fontSize = 10.sp)
        }
        Text(DecimalFormat("0.0").format(track.size / 1048576.0) + " MB", color = muted, fontSize = 11.sp)
    }
}


private fun isExcludedDuplicateFolder(name: String): Boolean =
    name.equals("duplikaty", ignoreCase = true) ||
        name.equals("duplicate", ignoreCase = true)

private fun refreshFolderMetadata(context: Context, treeUri: Uri, previous: List<Track>): List<Track> {
    val oldByUri = previous.associateBy { it.uri.toString() }
    val oldByPath = previous.associateBy { it.path.lowercase() }
    val root = DocumentFile.fromTreeUri(context, treeUri) ?: return emptyList()
    val refreshed = mutableListOf<Track>()

    fun walk(directory: DocumentFile, parentPath: String) {
        directory.listFiles().forEach { file ->
            val name = file.name.orEmpty()
            val relativePath = if (parentPath.isBlank()) name else "$parentPath/$name"
            if (file.isDirectory) {
                if (!isExcludedDuplicateFolder(name)) walk(file, relativePath)
            } else if (name.endsWith(".mp3", ignoreCase = true) && file.canRead()) {
                val previousTrack = oldByUri[file.uri.toString()] ?: oldByPath[relativePath.lowercase()]
                val retriever = MediaMetadataRetriever()
                val metadata = runCatching {
                    retriever.setDataSource(context, file.uri)
                    Track(
                        uri = file.uri, name = name, path = relativePath, size = file.length(),
                        artist = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_ARTIST).orEmpty(),
                        title = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_TITLE).orEmpty(),
                        album = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_ALBUM).orEmpty(),
                        year = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_YEAR).orEmpty(),
                        genre = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_GENRE).orEmpty(),
                        trackNumber = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_CD_TRACK_NUMBER).orEmpty(),
                        bitrate = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_BITRATE)?.toLongOrNull() ?: 0L,
                        sha256 = runCatching { sha256(context, file.uri) }.getOrDefault("")
                    )
                }.getOrNull()
                runCatching { retriever.release() }
                if (metadata != null) refreshed += metadata
            }
        }
    }

    walk(root, "")
    val groups = refreshed.filter { it.sha256.isNotBlank() }.groupBy { it.sha256 }.filterValues { it.size > 1 }
    val marks = mutableMapOf<String, Pair<Boolean, Boolean>>()
    groups.values.forEach { group ->
        val original = group.maxWithOrNull(compareBy<Track> { it.bitrate }.thenBy { it.size }.thenBy { it.path }) ?: return@forEach
        group.forEach { marks[it.uri.toString()] = (it.uri == original.uri) to true }
    }
    return refreshed.map { track ->
        val mark = marks[track.uri.toString()]
        if (mark == null) track.copy(duplicate = false, original = false)
        else track.copy(original = mark.first, duplicate = true)
    }
}

private suspend fun scanFolder(
    context: Context,
    treeUri: Uri,
    onProgress: (Float, String, Track?) -> Unit
): List<Track> = withContext(Dispatchers.IO) {
    val root = DocumentFile.fromTreeUri(context, treeUri) ?: return@withContext emptyList()
    val files = mutableListOf<Pair<DocumentFile, String>>()
    fun walk(dir: DocumentFile, parent: String) {
        dir.listFiles().forEach { child ->
            val relative = if (parent.isBlank()) child.name.orEmpty() else parent + "/" + child.name.orEmpty()
            if (child.isDirectory) {
                if (!isExcludedDuplicateFolder(child.name.orEmpty())) walk(child, relative)
            } else if (child.name?.endsWith(".mp3", true) == true) {
                files += child to relative
            }
        }
    }
    walk(root, "")
    val raw = mutableListOf<Track>()
    files.forEachIndexed { index, pair ->
        val file = pair.first
        val message = "Analizuję " + (index + 1) + "/" + files.size + ": " + file.name
        val hash = runCatching { sha256(context, file.uri) }.getOrDefault("")
        val retriever = MediaMetadataRetriever()
        val track = runCatching {
            retriever.setDataSource(context, file.uri)
            Track(
                file.uri, file.name.orEmpty(), pair.second, file.length(),
                retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_ARTIST).orEmpty(),
                retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_TITLE).orEmpty(),
                retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_ALBUM).orEmpty(),
                retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_YEAR).orEmpty(),
                retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_GENRE).orEmpty(),
                retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_CD_TRACK_NUMBER).orEmpty(),
                retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_BITRATE)?.toLongOrNull() ?: 0L,
                hash
            )
        }.getOrNull()
        runCatching { retriever.release() }
        if (track != null) raw += track
        // Publish progress and the newly scanned file on the UI thread, not after the whole folder finishes.
        withContext(kotlinx.coroutines.Dispatchers.Main) {
            onProgress((index + 1f) / files.size.coerceAtLeast(1), message, track)
        }
    }
    val groups = raw.filter { it.sha256.isNotBlank() }.groupBy { it.sha256 }.filterValues { it.size > 1 }
    val marks = mutableMapOf<String, Pair<Boolean, Boolean>>()
    groups.values.forEach { group ->
        val original = group.maxWithOrNull(compareBy<Track> { it.bitrate }.thenBy { it.size }.thenBy { it.path })!!
        group.forEach { marks[it.uri.toString()] = (it.uri == original.uri) to true }
    }
    raw.map { track ->
        val mark = marks[track.uri.toString()]
        if (mark == null) track else track.copy(original = mark.first, duplicate = true)
    }
}


private fun findDocumentByRelativePath(context: Context, treeUri: Uri, relativePath: String): DocumentFile? {
    val segments = relativePath.split('/').filter { it.isNotBlank() }
    if (segments.isEmpty()) return null
    var current = DocumentFile.fromTreeUri(context, treeUri) ?: return null
    for (segment in segments) current = current.findFile(segment) ?: return null
    return current
}

private fun renameDocumentToTitle(file: DocumentFile, title: String): DocumentFile? {
    val safe = title.filter { it.code >= 32 && it !in "<>:\"/\\\\|?*" }
        .split(Regex("\\s+")).joinToString(" ")
        .trim().trimEnd('.', ' ')
        .take(180).trimEnd('.', ' ')
    if (safe.isBlank() || safe == "." || safe == "..") return null

    val oldName = file.name ?: return null
    val extension = oldName.substringAfterLast('.', "").let { if (it.isNotBlank()) ".$it" else "" }
    val oldStem = oldName.removeSuffix(extension)
    if (safe.equals(oldStem, ignoreCase = true)) return null

    val parent = file.parentFile ?: return null
    var candidate = safe + extension
    var index = 2
    while (parent.findFile(candidate) != null && candidate != oldName) {
        candidate = "$safe ($index)$extension"
        index++
    }
    if (candidate == oldName || !file.renameTo(candidate)) return null
    return parent.findFile(candidate)
}

private fun sha256(context: Context, uri: Uri): String {
    val digest = MessageDigest.getInstance("SHA-256")
    context.contentResolver.openInputStream(uri)!!.use { input ->
        val buffer = ByteArray(256 * 1024)
        while (true) { val n = input.read(buffer); if (n <= 0) break; digest.update(buffer, 0, n) }
    }
    return digest.digest().joinToString("") { "%02x".format(it) }
}
