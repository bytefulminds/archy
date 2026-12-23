# Changelog

All notable changes to Archy. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and Archy uses
[semantic versioning](https://semver.org) from 0.1.0 on.

The first entry, 0.0.1, is the starting point: what Archy could do when the
public repository was created. Everything under [Unreleased] goes into the
next release.

## [Unreleased]

### Added

- **Videos at 100%.** Click a video (or the magnifier under it) to see it at
  its full size, drag it around with the hand, and click again to fit it to
  the pane, like a photo.
- **Frame grabs from a video.** The camera button under a video saves the
  frame on screen as a PNG at the video's full resolution, next to the video:
  `clip.mp4` gives `clip_framegrab_1.png`, then `_2` and so on. The grab is an
  unsaved change until you save the archive, and the video keeps playing
  where it was. From an archive that cannot be changed (RAR, a locked or
  nested archive) you pick a folder once and the grabs go there.
- **Light and dark.** Archy follows your system's light or dark appearance, and
  switches along when it changes. Choose one yourself under *Settings >
  General > Appearance*.
- **Quick Look.** Space shows the selected file large over the window, with
  the same preview as the column; the arrow keys go to the next file, Space or
  Esc closes it. For a video or music Space still plays and pauses, and the
  video or song goes on where it was when Quick Look opens or closes.
- **Recent archives** in the sidebar: click one to open it again. Archy keeps
  only their names and where they are; turn it off under *Settings > General*,
  which also forgets the list.
- **Search this folder and its subfolders**, next to the whole archive and the
  current folder, in the menu of the search field.
- **Show in folder.** Right-click a search result to go to the folder it is
  in, with the file selected.
- **Music** in the sidebar's *Show* list, next to images, videos and documents.
- **Keyboard shortcuts at a glance:** Ctrl+/ (Cmd+/ on macOS), or *⋯ >
  Keyboard shortcuts* and *Help > Keyboard shortcuts*.
- **Tidy the recent archives:** right-click one to remove it from the list, or
  clear the whole list.
- **Colours for CSS.** Stylesheets (.css, .scss, .less) get syntax colours:
  selectors, properties, values, numbers and colours, at-rules and comments.

### Changed

- A new look in the style of macOS and Windows: flat surfaces, the system font,
  smaller controls, and thumbnails like in Finder or Explorer (the whole
  picture, the name under it).
- One toolbar, in the title bar as on macOS and Windows: the sidebar and the
  preview on and off, back and forward, the path, the views, sorting, Save
  (with unsaved changes, and then the main button), Extract (it says what it
  will extract: all, the selection or "3 items"), search and a menu with the
  rest. On macOS the
  window keeps its own traffic lights, corners and shadow.
- The sidebar shows the open archive (name, items and size, the lock, a dot
  for unsaved changes and a button to close it), the kinds of files to show
  and recent archives. The path says "Edited" while there are unsaved
  changes.
- Three views in the toolbar (list, compact, thumbnails). The size of the
  thumbnails is a slider at the right of the status bar, from small to large
  in steps, and Archy remembers it; "Large thumbnails" as a start view became
  thumbnails at a large size. The button that finds the selection again moved
  to the left of the status bar.
- With no archive open, the window shows only a place to drop one, a button to
  choose one and the recent archives.
- In a narrow window the toolbar folds up: search becomes a button, Save and
  Extract keep only their icon, the views become one menu, and the path keeps
  at least the folder you are in. The window can be made much narrower.
- Menus no longer show icons (only some entries had one).
- Extracting starts with a sheet: what, where to (the last folder or
  Downloads), and whether to show the files when done. It then runs in the
  background with a ring in the toolbar; a click shows the details and Cancel,
  and when done the files. The "In the background" button is gone.
- The preview is one column: the file, its name with a line of details,
  "All details" (what the info button showed, now unfolded in place and
  remembered) and the buttons Extract and Full screen. The bars above and under
  the preview are gone, and with nothing selected it shows the folder you are
  in. The status bar under the list is lower.
- The thumbnails of text and code files follow the light or dark appearance.
- A long path folds up when it does not fit: the folders between the archive
  and the current one become "…", still clickable, with the name when you
  point at them.
- In a large folder of a 7z made with Store, the thumbnails of all videos are
  made in the background after the photos, instead of only when you scroll to
  them or filter on videos.
- The mouse's back and forward buttons work anywhere in the window (the
  preview, the sidebar, the path), also when pressed twice quickly.

### Fixed

- Windows: after a video had played, the window buttons showed a second, ghost
  set behind them. Windows now also draws the window's rounded corners, border
  and shadow itself, as for its own windows (rounded on Windows 11, square on
  Windows 10).
- Linux: a maximized window has square corners. On Windows and Linux the
  maximize button shows the right icon however the window was maximized
  (double click, Win+Up, snapping).
- Back and forward with a mouse whose software sends a swipe for its side
  buttons (Logitech Options+ on macOS, for one), and with a three-finger swipe
  on the trackpad.
- The toolbar's ⋯ menu showed the lock's whole explanation as one very wide
  line for an encrypted archive; it now says *Unlock for editing...* or *Lock
  again*.
- Hover highlights no longer flash over the files while a list scrolls; the
  file under the pointer lights up once the scrolling stops.
- On macOS, *Settings* is in the File menu too (and still under *Archy*).
- The ⋯ menu in the toolbar has an icon of its own (dots in a circle), no
  longer the same as *Other* in the sidebar.
- Archy could freeze while browsing, now and then: when a photo was opened in
  the preview at the same moment as a thumbnail was made. Fixed for images and
  PDFs, and a video played from memory no longer has to wait for Archy's other
  work (thumbnails, reading a folder) to get its next piece, so it stalls less.
- Going back to a folder whose thumbnails were already made could leave
  "Loading thumbnails 0 / 1" in the status bar for good.
- A shortened text in the status bar no longer reads "Loading......".
- The number of items and the size of the archive now follow files you add,
  delete or rename, and while searching the counts are those of the results.
- Renaming a folder in a zip or 7z left the old folder in the archive (with
  any empty folders in it) next to the renamed one; the whole folder moves now.

## [0.3.0] - 2026-10-12

### Added

- **New version notice.** If you allow it (Archy asks once), Archy checks at
  start-up whether a newer version is out and offers *Go to download*,
  *Later* or *Skip this version*. Only Archy's version number and your
  operating system are sent. On or off, and *Check now*, under *Settings >
  General > Updates*.
- **Edit encrypted zip archives.** An encrypted zip can now be unlocked (click
  the lock) to add, rename and delete files. Files you did not change are
  copied as they are, still encrypted with their own method; new and changed
  files are encrypted with AES-256 and the same password.
- **Previews of Word, Excel and PowerPoint files.** A .docx shows as a page
  with its headings, lists, tables and pictures, a .pptx as one card per slide,
  and a .xlsx as a table per sheet with the values Excel last calculated. Their
  thumbnails show the picture Office saved with the file, or a small page of
  their text. Macros are never run.
- **Show the selection.** A round button at the far left above the list
  scrolls the selected file back into view after you scrolled away in a long
  folder.
- **Sort by a timestamp in the name.** Files whose name starts with a Unix
  time (such as `1696512000--beach.jpg`, `1696512000-beach.jpg` or
  `1696512000123_IMG_0042.jpg`) can be sorted on that time, oldest or newest
  first; files without one follow, sorted by name. Choose *Timestamp in name*
  in the sort menu. In a folder with such names the list view shows the time
  as a date in its own column, and pointing at a name shows it too.
- **Thumbnails of documents.** In the thumbnail views, PDFs show the top of
  their first page, web pages and Markdown files a small rendered page, and
  text and code files their first lines. Files Archy cannot preview keep a
  dimmed icon, so you see at a glance what opens in the preview.
- **Starting screen.** Archy shows a small card with its logo while it starts,
  so a slow (cold) start no longer looks like nothing is happening.

### Changed

- The Mac download says it needs macOS 14 (Sonoma) or newer, which it already
  did, instead of failing to start on an older macOS.
- An encrypted 7z that is compressed can now be unlocked for editing too when
  it holds up to 1 GB; saving compresses it again, which the unlock dialog
  says takes about how long (a few minutes for 1 GB). Larger ones stay locked.
- Saving a zip is much faster: files that did not change are copied as they
  are instead of being unpacked and packed again, a renamed file is no longer
  read into memory, and a large save shows its progress and can be cancelled.
  The new version is checked before it replaces the original.
- Going back up a folder (with the path, Back or Up) keeps your place: the
  folder you came out of is selected and scrolled into view, instead of the
  list starting at the top again. Coming back into a folder puts the cursor
  on the file you were at.
- **Faster folders in large solid 7z archives**, without repacking them.
  Archy now unpacks compressed solid blocks itself: in an archive made by
  7-Zip with several threads it starts at the nearest point before a folder
  instead of at the start of the block (about ten times faster in our tests),
  it continues where it stopped when you move on to the next folder, and it
  no longer checks data it only unpacks to get past it.
- The tiles in the thumbnail views grow with the width of the list until
  another column fits, instead of leaving an empty band at the right.
- Archy starts faster: the video library for thumbnails is only loaded when
  the first video thumbnail is made.
- Web pages (HTML) and data files such as JSON, XML and YAML count as
  documents in the sidebar.
- A warning about a damaged image (such as "Corrupt JPEG data: premature end
  of data segment", shown when Archy runs from a terminal) now names the file
  and its folder in the archive, so you can find the photo.

### Fixed

- Videos get a thumbnail in every download. The video library was optional
  and could be left out of a build (the Linux download had no video
  thumbnails); it is now part of Archy, and every build checks that it works.
- Text files in a 7z can now be edited in the preview, as in a zip. Before,
  they stayed read-only even after the archive was unlocked.
- On macOS the window briefly shrank and grew back the first time a web page
  (HTML) was shown in the preview; it now stays put.
- A photo that was already unpacked kept showing the loading bar in the
  preview until a photo selected before it, still being unpacked, was done;
  it now shows at once. Photos you only pass while browsing quickly are no
  longer unpacked one after another in the background.
- Opening a folder in a very large solid 7z could look frozen: the bar under
  the file list stayed at "0 / N" until the first file was unpacked, which can
  take minutes, or stopped at a file such as "7 / 90" for as long. It now
  follows the data unpacked so far (a percentage, the amounts when you point
  at it), or moves as a busy bar with the time it has been busy.
- Large photos looked noisy (grainy, with stripes in fine patterns) in the
  preview until you zoomed in; they are now scaled down smoothly at every
  zoom level, in full screen and the slideshow too.
- Files of the "other" kind (such as web pages) had a camera badge in the
  thumbnail views, as if they were photos.
- The macOS app icon was a little larger than the icons of other apps in the
  Dock; it now follows Apple's icon grid.

## [0.2.1] - 2026-10-06

The first release with installers for macOS and Windows next to the Linux
AppImage, and a fix for HTML pages that closed Archy on macOS.

### Added

- `archy --self-test` checks an installation without opening a window: the
  libraries Archy needs, a 7z and an encrypted zip in memory, an HTML page,
  and its resources. The installers are checked with it before they are published.

### Fixed

- On macOS, opening an HTML page that uses a stylesheet closed Archy.
- Quitting Archy while an HTML page was shown could end in a crash.
- A file opened with Archy from the Finder (Open With, or a drop on the Dock
  icon) while Archy was still starting is now opened once the window is there.

## [0.2.0] - 2026-10-06

Photos, music and getting around: camera RAW and Photoshop previews, music in
the preview, a slideshow, back and forward, sorting, and archives inside an
archive (experimental). From this release on, every release comes with
downloads for Windows, macOS and Linux.

### Added

- **Downloads.** From this release on, each release on GitLab comes with an
  installer for Windows, a .dmg for macOS (Apple Silicon and Intel) and an
  AppImage for Linux, with the release notes from this changelog.
- **Camera RAW previews.** CR2, CR3, NEF, ARW, RAF, ORF, RW2, PEF, DNG and
  more show the preview the camera stores inside the file (often full or half
  resolution) as thumbnail and preview, upright, with the camera details. No
  RAW converter needed.
- **Photoshop previews.** PSD files show their flattened image, or their
  thumbnail when that cannot be read.
- **Music.** MP3, FLAC, WAV, M4A/AAC, Ogg, Opus, WMA and AIFF play in the
  preview, with cover art, title, artist and album.
- **Slideshow.** F5 or the play button under a photo shows the folder's photos
  full screen, one after another. Only photos Archy can show are included: no
  files too large for memory or that cannot be decoded. When the mouse moves, a
  bar appears with previous, play/pause, next, the time per photo (4 s by
  default) and stop; Space and Esc work too. When the mouse rests for 2.5
  seconds, the bar and the mouse pointer hide.
- **Back and forward.** Arrows at the start of the path, the mouse's back and
  forward buttons and Alt+Left / Alt+Right (Cmd+[ / Cmd+] on macOS) go back and
  forward through the folders you visited.
- **Folders next to this one.** Click a / in the path for the folders at that
  level: a short list (20 at most) with a field to type in, so hundreds of
  folders stay manageable.
- **Archives inside an archive (experimental).** Double-click a zip, 7z or tar
  inside the archive to open it like a folder: from memory, read-only, with
  the way back in the path.
- **About Archy** in Settings: the version, made by Bytefulminds, the license,
  and the open source software Archy uses with their licenses.
- **Sort in every view.** A sort button next to the views sorts the folder by
  name, type, size or date modified, ascending or descending; it works in the
  thumbnail views too and follows the column headers of the list view. Folders
  always stay first, and Archy remembers the choice.

### Changed

- The view buttons above the file list show only their icons when the window
  is too narrow for their labels.
- The file name (or "No file selected") is centred in the preview header.
- Items with the same size or date (such as folders) are ordered by name
  instead of in no particular order.
- Settings > About includes the license text of libarchive, which the
  installers bundle for rar and other formats.

### Fixed

- After a click on empty space, or going to another folder, the status strip
  and the preview still showed the file that was selected before.
- The icon on the active view button was hard to see on its teal background.
- Opening another archive could show thumbnails from the previous one for
  files with the same path.
- The grey path (in search results) and size under a selected thumbnail were
  hard to read on the teal selection; they are now shown in a light colour.
- Closing an archive (or opening another one) while a folder was still
  loading, or with a file selected, left the selection and the progress bars in
  the status strip under the file list until the next archive opened. Leaving a
  folder while it loads also ends its progress bar now.

## [0.1.0] - 2026-10-04

The first release with the big-backup work: direct reads from stored 7z
archives, rendered previews, find in a file and a manual. Installers for
Windows, macOS and Linux follow.

### Added

- **Text previews with colour and structure.** JSON, YAML, TOML, HTML/XML and
  Markdown are shown with syntax colours (the colours of VS Code's dark theme).
  CSV and TSV get "rainbow" columns: every column its own colour, with the
  delimiter detected automatically and quoted fields followed across lines.
- **Rendered views with a switch to the source.** HTML and Markdown open
  rendered, CSV opens as a table; a Rendered/Source (Table/Source) switch shows
  the text behind it, and the choice is remembered for the session. HTML is
  shown on a white page, Markdown in Archy's own colours.
- **Pages use their own stylesheets and images from the archive.** A rendered
  HTML or Markdown file reads the CSS and images it refers to from the same
  archive, in memory. Nothing outside the archive is ever loaded: no remote
  images, fonts or scripts, and links do not navigate away.
- **Find in the previewed file.** Ctrl+F (Cmd+F on macOS) with the focus in a
  text preview searches that file: all matches highlighted, Enter / Shift+Enter
  for the next / previous one, Esc to close. Works in the source, the rendered
  page and the CSV table. With the focus elsewhere, Ctrl+F still filters the
  current folder.
- **Draggable video seek bar.** The handle can now be dragged; the time follows
  the handle while dragging. Clicking still jumps.
- **HEIC, HEIF, AVIF and TIFF photos.** iPhone photos (HEIC) preview and get
  thumbnails on every platform: through Qt on macOS, through pi-heif elsewhere
  (pi-heif is the decode-only build of pillow-heif, without the GPL encoder).
  AVIF goes through Pillow.
- **Videos in a stored 7z play straight from the archive.** In a 7z made with
  Store (no compression), encrypted or not, a video starts at once and is read
  while it plays, instead of being loaded into memory first; it no longer has
  to fit in memory at all. PDFs open the same way.
- **Web pages look the way a browser shows them.** HTML is now rendered by
  Chromium (QtWebEngine), so all of CSS works: flexbox, grid, gradients,
  variables, web fonts packed next to the page. It stays offline and in
  memory: an off-the-record profile, the page and its files served from the
  archive only, every other request blocked, no JavaScript, and links do not
  navigate. Find (Ctrl+F) works in it too. Where QtWebEngine is not available,
  Qt's own renderer is used as before.
- **File details under the name.** The line under the file name in the preview
  now shows what is useful for that file instead of repeating the type and size
  from the bottom of the pane: a photo's size in pixels, camera, exposure and
  date taken; a video's length, resolution, frame rate and codec; a PDF's page
  count, title and author; a text file's lines and encoding; a folder's number
  of items. The info window lists them all, including the lens.
- **Mixed 7z archives are pointed out.** When a 7z made with Store also holds
  files in compressed blocks (7-Zip adds dragged files compressed without
  asking), a notice above the file list says how many, because those files open
  much slower. No dialog: it is information only.
- `CHANGELOG.md` (this file).

### Changed

- **Stored 7z archives are read directly.** Archy reads a file from a 7z made
  with Store by seeking to it (also with AES-256, which can be decrypted from
  any 16-byte boundary), instead of going through py7zr's index walk. On a
  100,000-file backup a single read went from about 0.3 s to under a
  millisecond, and a click on a photo no longer waits for the folder that is
  being loaded in the background.
- Video thumbnails from a stored 7z read only the part of the video they need,
  one video at a time.
- Archy needs more disk space once installed: QtWebEngine, which draws the web
  pages, adds about 200 MB.
- The README is now a showcase with screenshots: what Archy can do, how to
  start, and the current version. All the detail moved to the new
  [MANUAL.md](MANUAL.md). The screenshots are made from a synthetic demo
  archive by `scripts/readme_screenshots/take_screenshots.py`.
- The open-source repository is generated from an allowlist
  (`scripts/export_public.py` in the maintainers' repository).

### Fixed

- **Photos are shown upright.** The camera's orientation (EXIF) is now applied
  in the preview and the thumbnails; portrait photos from cameras and phones
  were shown on their side.
- **Video thumbnails are upright.** Portrait clips from phones (stored as
  landscape frames with a rotation flag) got sideways thumbnails.
- Clicking a photo or video in a large encrypted 7z while its folder was still
  loading waited for the whole folder to finish (25 s in a test with 250 large
  photos; now 0.5 s).
- `scripts/check_libarchive.py` crashed on a function that no longer existed.
- The zoom percentage under a photo could fall outside its button in a small
  window (the button kept the width of the previous, shorter value).
- The Compressed and Ratio columns no longer show a misleading size (such as
  "1148%") for files in a solid 7z block, where the compressed size belongs to
  the whole block and not to one file; they are left empty instead.

## [0.0.1] - 2026-10-01

The first public version: the state of Archy when the repository was created.

### Archives

- Reads zip (including ZipCrypto and WinZip AES), 7z (including AES-256 with
  encrypted file names), tar, tar.gz, tar.bz2 and tar.xz on every platform;
  with libarchive installed also rar, iso, cpio, cab, xar and ar.
- Large archives: 7z files with more than 65,536 entries, the index read on a
  background thread with a spinner, and a whole folder decoded in one pass
  with all thumbnails made along the way (fast on solid 7z backups).
- Passwords are asked once per archive and kept in memory only.

### Previews, all in memory

- Images, video (play/pause, 10 s steps, frame-by-frame stepping while paused,
  full screen), PDF, and text and source code with automatic encoding
  detection and colour emoji.
- Four views (list, compact, thumbnails, large thumbnails), a sidebar that
  filters by type, search through the whole archive (Ctrl+Shift+F) and a filter
  for the current folder (Ctrl+F).

### Extracting and editing

- Extract a selection or everything, with a progress window (current file,
  speed, time left), CRC checks, cancel or continue in the background, and
  drag-out to extract where you drop.
- Edit zip and 7z: add files and folders (also by dragging them in), create
  folders, rename, delete and edit text files. Changes are collected and
  written on save as a complete new version next to the original, checked,
  and only then put in its place. A 7z is saved as a stream on a background
  thread and keeps its password, encrypted names, Store or compression,
  non-solid blocks and file times.
- An edit lock with a tooltip that says why: encrypted archives start locked;
  an encrypted 7z made with Store can be unlocked on purpose.

### Privacy and memory

- Nothing is written to disk except when extracting or saving. An optional
  temp-files mode (off by default) takes over for folders or videos that do
  not fit in memory, always encrypted with AES-256 and a key that exists only
  in memory for that session.
- A memory budget of its own (a share of RAM with a reserve for the system),
  with every buffer adjustable in Settings > Advanced.

### Interface

- The "Soft Depth" dark theme with adjustable accent colours; settings for
  language, start view, density, preview fit, temp files and memory.
- English and Dutch, following the system language; another language is one
  JSON file (see TRANSLATING.md).
- Opens archives from the command line, "Open with" (Windows, Linux) and the
  Dock (macOS).

[Unreleased]: https://gitlab.com/bytefulminds/archy/-/compare/v0.3.0...main
[0.3.0]: https://gitlab.com/bytefulminds/archy/-/compare/v0.2.1...v0.3.0
[0.2.1]: https://gitlab.com/bytefulminds/archy/-/compare/v0.2.0...v0.2.1
[0.2.0]: https://gitlab.com/bytefulminds/archy/-/compare/v0.1.0...v0.2.0
[0.1.0]: https://gitlab.com/bytefulminds/archy/-/compare/v0.0.1...v0.1.0
[0.0.1]: https://gitlab.com/bytefulminds/archy/-/tags/v0.0.1
