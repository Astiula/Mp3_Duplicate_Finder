package pl.kondar.mp3playlistmaker;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.DocumentsContract;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.BaseAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;
import android.widget.Toast;

import androidx.documentfile.provider.DocumentFile;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private static final int REQUEST_TREE = 101;
    private static final int REQUEST_M3U = 102;
    private static final String PREFS = "playlist_settings";
    private static final int INK = Color.rgb(19, 32, 59);
    private static final int ACCENT = Color.rgb(36, 201, 216);

    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ArrayList<Track> tracks = new ArrayList<>();
    private final Set<String> selectedPaths = new HashSet<>();
    private Uri treeUri;
    private DocumentFile rootFolder;
    private String filterText = "";
    private TextView status;
    private TextView folderLabel;
    private ListView availableList;
    private ListView selectedList;
    private TrackAdapter availableAdapter;
    private TrackAdapter selectedAdapter;

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        buildUi();
        String saved = getSharedPreferences(PREFS, MODE_PRIVATE).getString("tree_uri", null);
        if (saved != null) {
            treeUri = Uri.parse(saved);
            rootFolder = DocumentFile.fromTreeUri(this, treeUri);
            if (rootFolder != null && rootFolder.canRead()) {
                folderLabel.setText("Wybrany folder: " + safeName(rootFolder));
                scanTree();
            }
        }
    }

    private void buildUi() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(14), dp(12), dp(14), dp(10));
        page.setBackgroundColor(Color.rgb(244, 247, 252));

        TextView title = new TextView(this);
        title.setText("MP3 → Playlista M3U");
        title.setTextColor(INK);
        title.setTextSize(22);
        title.setGravity(Gravity.CENTER_VERTICAL);
        title.setTypeface(null, 1);
        page.addView(title, matchWrap());

        LinearLayout row1 = new LinearLayout(this);
        row1.setOrientation(LinearLayout.HORIZONTAL);
        Button choose = button("Wybierz folder i skanuj");
        choose.setOnClickListener(v -> chooseFolder());
        Button importButton = button("Wczytaj M3U");
        importButton.setOnClickListener(v -> chooseM3u());
        row1.addView(choose, new LinearLayout.LayoutParams(0, dp(48), 1));
        addGap(row1, 8);
        row1.addView(importButton, new LinearLayout.LayoutParams(0, dp(48), 1));
        page.addView(row1, matchWrap());

        folderLabel = text("Nie wybrano folderu", 13, Color.DKGRAY);
        folderLabel.setPadding(dp(2), dp(7), dp(2), dp(7));
        page.addView(folderLabel, matchWrap());

        EditText search = new EditText(this);
        search.setSingleLine(true);
        search.setTextSize(15);
        search.setHint("Filtruj pliki MP3…");
        search.setPadding(dp(12), 0, dp(12), 0);
        search.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) { }
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {
                filterText = s.toString().toLowerCase(Locale.ROOT).trim();
                refreshLists();
            }
            @Override public void afterTextChanged(Editable s) { }
        });
        page.addView(search, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(50)));

        LinearLayout selectionButtons = new LinearLayout(this);
        selectionButtons.setOrientation(LinearLayout.HORIZONTAL);
        Button selectVisible = button("Zaznacz widoczne");
        selectVisible.setOnClickListener(v -> {
            for (Track track : visibleTracks()) selectedPaths.add(track.path);
            refreshLists();
        });
        Button clear = button("Odznacz wszystko");
        clear.setOnClickListener(v -> {
            selectedPaths.clear();
            refreshLists();
        });
        selectionButtons.addView(selectVisible, new LinearLayout.LayoutParams(0, dp(44), 1));
        addGap(selectionButtons, 8);
        selectionButtons.addView(clear, new LinearLayout.LayoutParams(0, dp(44), 1));
        page.addView(selectionButtons, matchWrap());

        TextView allHeading = heading("Dostępne pliki — dotknij checkboxa, aby dodać");
        page.addView(allHeading, matchWrap());
        availableList = new ListView(this);
        availableList.setDividerHeight(dp(1));
        availableAdapter = new TrackAdapter(false);
        availableList.setAdapter(availableAdapter);
        page.addView(availableList, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1.15f));

        TextView chosenHeading = heading("Wybrane do playlisty");
        page.addView(chosenHeading, matchWrap());
        selectedList = new ListView(this);
        selectedList.setDividerHeight(dp(1));
        selectedAdapter = new TrackAdapter(true);
        selectedList.setAdapter(selectedAdapter);
        page.addView(selectedList, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 0.85f));

        Button save = button("Zapisz M3U w wybranym folderze");
        save.setOnClickListener(v -> saveM3u());
        page.addView(save, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(50)));
        status = text("Wybierz folder z muzyką lub wczytaj playlistę.", 13, INK);
        status.setPadding(dp(2), dp(5), dp(2), 0);
        page.addView(status, matchWrap());
        setContentView(page);
    }

    private void chooseFolder() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(intent, REQUEST_TREE);
    }

    private void chooseM3u() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"audio/x-mpegurl", "application/vnd.apple.mpegurl", "text/plain"});
        startActivityForResult(intent, REQUEST_M3U);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (resultCode != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        if (requestCode == REQUEST_TREE) {
            int flags = data.getFlags() & (Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
            try {
                getContentResolver().takePersistableUriPermission(uri, flags);
            } catch (SecurityException ignored) { }
            treeUri = uri;
            rootFolder = DocumentFile.fromTreeUri(this, uri);
            getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString("tree_uri", uri.toString()).apply();
            selectedPaths.clear();
            folderLabel.setText("Wybrany folder: " + safeName(rootFolder));
            scanTree();
        } else if (requestCode == REQUEST_M3U) {
            importM3u(uri);
        }
    }

    private void scanTree() {
        if (rootFolder == null) {
            toast("Nie można otworzyć wybranego folderu.");
            return;
        }
        status.setText("Skanowanie folderu i podfolderów…");
        Uri currentTree = treeUri;
        DocumentFile folder = rootFolder;
        worker.execute(() -> {
            ArrayList<Track> found = new ArrayList<>();
            try {
                walk(folder, "", found);
                Collections.sort(found, Comparator.comparing(t -> t.path.toLowerCase(Locale.ROOT)));
                main.post(() -> {
                    if (currentTree == null || !currentTree.equals(treeUri)) return;
                    tracks.clear();
                    tracks.addAll(found);
                    refreshLists();
                    status.setText("Znaleziono " + tracks.size() + " plików MP3.");
                });
            } catch (Exception e) {
                main.post(() -> status.setText("Błąd skanowania: " + e.getMessage()));
            }
        });
    }

    private void walk(DocumentFile directory, String prefix, ArrayList<Track> output) {
        DocumentFile[] children = directory.listFiles();
        for (DocumentFile child : children) {
            String name = child.getName();
            if (name == null || name.isEmpty()) continue;
            if (child.isDirectory()) {
                walk(child, prefix + name + "/", output);
            } else if (name.toLowerCase(Locale.ROOT).endsWith(".mp3")) {
                output.add(new Track(prefix + name, child.getUri()));
            }
        }
    }

    private void importM3u(Uri uri) {
        if (tracks.isEmpty()) {
            toast("Najpierw wybierz folder muzyki i poczekaj na zakończenie skanowania.");
            return;
        }
        status.setText("Wczytywanie playlisty M3U…");
        worker.execute(() -> {
            int matched = 0;
            int missing = 0;
            try (InputStream input = getContentResolver().openInputStream(uri)) {
                if (input == null) throw new IllegalStateException("Nie można odczytać pliku.");
                BufferedReader reader = new BufferedReader(new InputStreamReader(input, StandardCharsets.UTF_8));
                HashSet<String> wanted = new HashSet<>();
                String line;
                while ((line = reader.readLine()) != null) {
                    String value = line.trim().replace('\\', '/');
                    if (value.isEmpty() || value.startsWith("#")) continue;
                    while (value.startsWith("./")) value = value.substring(2);
                    wanted.add(value);
                }
                HashMap<String, String> knownPaths = new HashMap<>();
                for (Track track : tracks) knownPaths.put(track.path.toLowerCase(Locale.ROOT), track.path);
                HashSet<String> found = new HashSet<>();
                for (String value : wanted) {
                    String candidate = value.toLowerCase(Locale.ROOT);
                    while (!candidate.isEmpty()) {
                        String matchedPath = knownPaths.get(candidate);
                        if (matchedPath != null) {
                            found.add(matchedPath);
                            break;
                        }
                        int slash = candidate.indexOf('/');
                        if (slash < 0) break;
                        candidate = candidate.substring(slash + 1);
                    }
                }
                matched = found.size();
                missing = Math.max(0, wanted.size() - matched);
                selectedPaths.clear();
                selectedPaths.addAll(found);
                final int finalMatched = matched;
                final int finalMissing = missing;
                main.post(() -> {
                    refreshLists();
                    status.setText("Wczytano M3U: zaznaczono " + finalMatched + ", pominięto " + finalMissing + ".");
                });
            } catch (Exception e) {
                main.post(() -> status.setText("Błąd wczytywania M3U: " + e.getMessage()));
            }
        });
    }

    private void saveM3u() {
        if (rootFolder == null || !rootFolder.canWrite()) {
            toast("Wybierz folder muzyki z prawem zapisu.");
            return;
        }
        ArrayList<Track> chosen = selectedTracks();
        if (chosen.isEmpty()) {
            toast("Zaznacz pliki MP3 do playlisty.");
            return;
        }
        DocumentFile target = rootFolder.findFile("playlista.m3u");
        if (target != null) target.delete();
        target = rootFolder.createFile("audio/x-mpegurl", "playlista.m3u");
        if (target == null) target = rootFolder.createFile("text/plain", "playlista.m3u");
        if (target == null) {
            toast("Nie udało się utworzyć playlisty w wybranym folderze.");
            return;
        }
        try (OutputStream output = getContentResolver().openOutputStream(target.getUri(), "w")) {
            if (output == null) throw new IllegalStateException("Nie można zapisać pliku.");
            StringBuilder contents = new StringBuilder("#EXTM3U\n");
            for (Track track : chosen) contents.append(track.path).append('\n');
            output.write(contents.toString().getBytes(StandardCharsets.UTF_8));
            status.setText("Zapisano " + chosen.size() + " utworów w " + safeName(rootFolder) + "/playlista.m3u.");
        } catch (Exception e) {
            toast("Błąd zapisu: " + e.getMessage());
        }
    }

    private ArrayList<Track> visibleTracks() {
        ArrayList<Track> result = new ArrayList<>();
        for (Track track : tracks) {
            if (track.path.toLowerCase(Locale.ROOT).contains(filterText)) result.add(track);
        }
        return result;
    }

    private ArrayList<Track> selectedTracks() {
        ArrayList<Track> result = new ArrayList<>();
        for (Track track : tracks) if (selectedPaths.contains(track.path)) result.add(track);
        return result;
    }

    private void refreshLists() {
        if (availableAdapter != null) availableAdapter.notifyDataSetChanged();
        if (selectedAdapter != null) selectedAdapter.notifyDataSetChanged();
        if (status != null && !tracks.isEmpty()) {
            status.setText("Pliki: " + tracks.size() + " • wybrane: " + selectedPaths.size());
        }
    }

    private final class TrackAdapter extends BaseAdapter {
        private final boolean selectedOnly;
        TrackAdapter(boolean selectedOnly) { this.selectedOnly = selectedOnly; }
        private List<Track> items() { return selectedOnly ? selectedTracks() : visibleTracks(); }
        @Override public int getCount() { return items().size(); }
        @Override public Object getItem(int position) { return items().get(position); }
        @Override public long getItemId(int position) { return position; }
        @Override public View getView(int position, View convertView, ViewGroup parent) {
            Track track = items().get(position);
            CheckBox check = new CheckBox(MainActivity.this);
            check.setText(track.path);
            check.setTextSize(14);
            check.setTextColor(INK);
            check.setMinHeight(dp(46));
            check.setPadding(dp(8), dp(2), dp(8), dp(2));
            check.setButtonTintList(ColorStateList.valueOf(ACCENT));
            check.setChecked(selectedPaths.contains(track.path));
            check.setOnCheckedChangeListener((button, checked) -> {
                if (checked) selectedPaths.add(track.path);
                else selectedPaths.remove(track.path);
                if (status != null) status.setText("Pliki: " + tracks.size() + " • wybrane: " + selectedPaths.size());
                if (availableAdapter != null) availableAdapter.notifyDataSetChanged();
                if (selectedAdapter != null) selectedAdapter.notifyDataSetChanged();
            });
            return check;
        }
    }

    private Button button(String label) {
        Button button = new Button(this);
        button.setText(label);
        button.setTextSize(13);
        return button;
    }

    private TextView heading(String label) {
        TextView view = text(label, 14, INK);
        view.setTypeface(null, 1);
        view.setPadding(dp(2), dp(8), dp(2), dp(3));
        return view;
    }

    private TextView text(String value, int size, int color) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(color);
        return view;
    }

    private LinearLayout.LayoutParams matchWrap() {
        return new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
    }

    private void addGap(LinearLayout parent, int widthDp) {
        View gap = new View(this);
        parent.addView(gap, new LinearLayout.LayoutParams(dp(widthDp), 1));
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private void toast(String message) { Toast.makeText(this, message, Toast.LENGTH_LONG).show(); }
    private String safeName(DocumentFile file) {
        if (file == null || file.getName() == null) return "folder";
        return file.getName();
    }

    @Override
    protected void onDestroy() {
        worker.shutdownNow();
        super.onDestroy();
    }

    private static final class Track {
        final String path;
        final Uri uri;
        Track(String path, Uri uri) { this.path = path; this.uri = uri; }
    }
}
