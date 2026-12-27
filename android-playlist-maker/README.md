# MP3 Playlist Maker for Android

Android companion app for scanning an MP3 folder and creating car-friendly M3U playlists.

## Features

- Select a folder through Android's Storage Access Framework and scan its subfolders.
- Select tracks with checkboxes; view the selected tracks separately.
- Filter by folder or filename and select all visible results.
- Import an M3U playlist and select matching tracks from the chosen folder.
- Save `playlista.m3u` in the selected music folder using relative paths, suitable for copying the folder tree to a car USB drive.
- Persist access to the selected folder; the app rescans it on the next launch.

The app requests access only to the folder selected by the user. It does not ask for broad storage access.

## Build

GitHub Actions builds a debug APK on pushes to the `android-playlist-maker` branch. The APK is published as the workflow artifact `MP3-Playlist-Maker-Android-debug`.
