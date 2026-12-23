from __future__ import annotations

import sys

from archy.ui.theme import palette

# The QSS for all the chrome, in the platform-style design: flat surfaces in a
# light or a dark appearance, 1px separators instead of borders around every
# block, small radii, one primary button, and colour only where it means
# something (accent, selection, warnings). Item views, native controls and the
# few painters read the QPalette and the tokens directly (palette.py).
#
# _TEMPLATE is a str.format template: "{{"/"}}" are literal CSS braces and
# "{NAME}" placeholders are filled from the palette tokens at build time, so a
# switch of appearance or accent is picked up on the next stylesheet() call.
# "{_R}" / "{_R2}" are the control and panel radii of the platform (smaller on
# Windows); the "{_FILL_*}" keys are accent-tinted fills computed below.

_TEMPLATE = """
    QWidget {{ color: {TEXT_PRIMARY}; }}
    QMainWindow {{ background: transparent; }}

    /* ---- dialogs: the same shell as the window ---- */
    QDialog {{ background: transparent; }}
    QFrame#dialogRoot {{
        background: {WIN};
        border: 1px solid {SEP};
        border-radius: {_WINDOW_RADIUS}px;
    }}
    QFrame#dialogHeader {{
        background: transparent;
        border-bottom: 1px solid {SEP};
        border-top-left-radius: {_WINDOW_RADIUS}px;
        border-top-right-radius: {_WINDOW_RADIUS}px;
        min-height: 40px;
        max-height: 40px;
    }}
    QLabel#dialogTitle {{ font-size: 13px; font-weight: 600; }}
    QLabel#dialogText {{ color: {TEXT_PRIMARY}; background: transparent; font-size: 13px; }}
    QLineEdit#dialogField {{
        background: {WELL};
        border: 1px solid {BTN_BORDER};
        border-radius: {_R}px;
        min-height: 28px;
        padding: 0 8px;
        selection-background-color: {ACCENT};
        selection-color: {ACCENT_ON};
    }}
    QLineEdit#dialogField:focus {{ border: 1px solid {ACCENT}; }}
    QCheckBox#dialogCheck {{ color: {TEXT_SECONDARY}; font-size: 12px; spacing: 8px; }}
    QCheckBox#dialogCheck::indicator, QCheckBox::indicator {{
        width: 14px; height: 14px; border-radius: 4px;
        border: 1px solid {BORDER_STRONG}; background: {RAISED};
    }}
    QCheckBox#dialogCheck::indicator:checked, QCheckBox::indicator:checked {{
        background: {ACCENT}; border-color: {ACCENT};
    }}
    QMessageBox, QInputDialog {{ background: {WIN}; color: {TEXT_PRIMARY}; }}
    QMessageBox QLabel, QInputDialog QLabel {{
        color: {TEXT_PRIMARY}; background: transparent; font-size: 13px;
    }}

    /* ---- the window ---- */
    QFrame#windowRoot {{
        background: {WIN};
        border: {_ROOT_BORDER};
        border-radius: {_MAIN_RADIUS}px;
    }}
    /* the toolbar, which is also the title bar */
    QFrame#windowHeader {{
        background: {WIN};
        border-bottom: 1px solid {SEP};
        border-top-left-radius: {_INNER_RADIUS}px;
        border-top-right-radius: {_INNER_RADIUS}px;
        min-height: 52px;
        max-height: 52px;
    }}
    QToolButton#toolbarIcon, QToolButton#navButton {{
        background: transparent; border: none; border-radius: {_R}px;
        padding: 0; min-width: 30px; max-width: 30px; min-height: 28px; max-height: 28px;
    }}
    QToolButton#toolbarIcon:hover, QToolButton#navButton:hover {{ background: {HOVER}; }}
    QToolButton#toolbarIcon:pressed, QToolButton#navButton:pressed {{
        background: {HOVER_STRONG};
    }}
    QToolButton#toolbarIcon:checked {{ background: transparent; }}
    QToolButton#toolbarIcon:checked:hover {{ background: {HOVER}; }}
    QToolButton#toolbarIcon::menu-indicator {{ image: none; width: 0; }}
    QToolButton#navButton {{ min-width: 26px; max-width: 26px; }}
    QToolButton#toolbarButton {{
        background: {RAISED}; color: {TEXT_PRIMARY};
        border: 1px solid {BTN_BORDER}; border-radius: {_R}px;
        padding: 0 10px; min-height: 26px; max-height: 26px;
        font-size: 13px; font-weight: 500;
    }}
    QToolButton#toolbarButton:hover {{ background: {RAISED_HOVER}; }}
    QToolButton#toolbarButton:pressed {{ background: {PRESSED}; }}
    QToolButton#toolbarPrimary {{
        background: {ACCENT}; color: {ACCENT_ON};
        border: 1px solid transparent; border-radius: {_R}px;
        padding: 0 12px; min-height: 26px; max-height: 26px;
        font-size: 13px; font-weight: 500;
    }}
    QToolButton#toolbarPrimary:hover {{ background: {ACCENT_HOVER}; }}
    QToolButton#toolbarPrimary:pressed {{ background: {ACCENT_PRESSED}; }}
    QToolButton#toolbarPrimary:disabled {{
        background: {RAISED}; color: {TEXT_DISABLED}; border-color: {BTN_BORDER};
    }}
    QLabel#editedTag {{ color: {TEXT_SECONDARY}; font-size: 12px; padding-left: 4px; }}
    QLabel#crumbTitle {{ color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600; }}
    QFrame#headerSearch {{
        background: {WELL};
        border: 1px solid {BTN_BORDER};
        border-radius: {_R}px;
        min-height: 26px;
        max-height: 26px;
    }}
    QToolButton#searchScope {{
        background: transparent; border: none; border-radius: {_R}px; padding: 0 2px;
        min-height: 22px; max-height: 22px;
    }}
    QToolButton#searchScope:hover {{ background: {HOVER}; }}
    QToolButton#searchScope::menu-indicator {{ image: none; width: 0; }}
    QFrame#headerSearch:focus-within {{ border: 1px solid {ACCENT}; }}
    QLineEdit#searchField {{
        border: none; background: transparent; padding: 0; font-size: 13px;
    }}
    QLineEdit#searchField:focus {{ border: none; }}

    /* window controls (min / max / close) */
    QToolButton#winCtl, QToolButton#winClose {{
        background: transparent; border: none; border-radius: 0;
        padding: 0; margin: 0;
    }}
    QToolButton#winClose {{ border-top-right-radius: {_INNER_RADIUS}px; }}
    QToolButton#winCtl:hover {{ background: {HOVER_STRONG}; }}
    QToolButton#winClose:hover {{ background: #C42B1C; }}
    /* maximized or full screen: square corners, like any maximized window */
    QFrame#windowRoot[square="true"], QFrame#windowHeader[square="true"],
    QFrame#previewPanel[square="true"], QToolButton#winClose[square="true"] {{
        border-radius: 0;
    }}
    QFrame#windowRoot[square="true"] {{ border: none; }}

    /* ---- sidebar ---- */
    QFrame#archiveSidebar {{ background: {SIDEBAR}; border: none; }}
    QLabel#sidebarTitle {{
        color: {TEXT_SECONDARY}; font-size: 11px; font-weight: 600;
        padding: 10px 8px 4px;
    }}
    QLabel#archiveName {{ color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600; }}
    QLabel#dirtyDot {{ color: {ACCENT_TEXT}; font-size: 10px; }}
    QToolButton#archiveClose {{
        background: transparent; border: none; border-radius: {_R}px; padding: 3px;
    }}
    QToolButton#archiveClose:hover {{ background: {HOVER}; }}
    QToolButton#sidebarOpen {{
        background: transparent; color: {ACCENT_TEXT};
        border: none; border-radius: {_R}px; padding: 2px 6px; font-size: 11px;
        font-weight: 600;
    }}
    QToolButton#sidebarOpen:hover {{ background: {HOVER}; }}
    QToolButton#recentItem {{
        background: transparent; border: none; border-radius: {_R}px; padding: 0;
    }}
    QToolButton#recentItem:hover {{ background: {HOVER}; }}
    QLabel#folderLabel {{ color: {TEXT_PRIMARY}; font-size: 13px; }}
    QToolButton#folderItem {{
        background: transparent; color: {TEXT_PRIMARY};
        border: none; border-radius: {_R}px; padding: 0; text-align: left;
        font-size: 13px;
    }}
    QToolButton#folderItem:hover {{ background: {HOVER}; }}
    QToolButton#folderItem:checked {{ background: {SEL_BOX}; color: {TEXT_PRIMARY}; }}
    QLabel#folderCount {{ color: {TEXT_DISABLED}; font-size: 11px; }}
    QLabel#folderCount[active="true"] {{ color: {TEXT_SECONDARY}; }}
    QLabel#summaryValue {{ color: {TEXT_SECONDARY}; font-size: 11px; }}

    /* ---- file panel ---- */
    QFrame#filePanel {{ background: {CONTENT}; border: none; }}
    /* the start page: a place to drop an archive */
    QFrame#dropZone {{
        background: transparent;
        border: 2px dashed {BORDER_STRONG};
        border-radius: 12px;
    }}
    QFrame#dropZone[dropping="true"] {{
        background: {_FILL_ACCENT_07}; border: 2px dashed {ACCENT};
    }}
    QLabel#startTitle {{ color: {TEXT_PRIMARY}; font-size: 17px; font-weight: 600; }}
    QLabel#startText {{ color: {TEXT_SECONDARY}; font-size: 13px; }}
    QFrame#archiveNotice {{
        background: {_FILL_WARNING_14};
        border: none;
        border-bottom: 1px solid {_FILL_WARNING_35};
    }}
    QLabel#noticeTitle {{ color: {TEXT_PRIMARY}; font-weight: 600; font-size: 12px; }}
    QLabel#noticeText {{ color: {TEXT_SECONDARY}; font-size: 12px; }}
    QToolButton#noticeClose {{
        background: transparent; border: none; border-radius: {_R}px; padding: 3px;
    }}
    QToolButton#noticeClose:hover {{ background: {HOVER_STRONG}; }}
    QFrame#breadcrumb {{ background: transparent; border: none; }}
    QToolButton#crumb {{
        background: transparent; color: {TEXT_SECONDARY};
        border: none; border-radius: {_R}px; padding: 3px 6px; font-size: 13px;
    }}
    QToolButton#crumb:hover {{ background: {HOVER}; color: {TEXT_PRIMARY}; }}
    QToolButton#crumb:disabled {{ color: {TEXT_PRIMARY}; font-weight: 600; }}
    QToolButton#crumb {{ min-height: 24px; max-height: 24px; }}
    QLabel#crumbSep {{ color: {TEXT_DISABLED}; }}
    QToolButton#crumbSep {{
        background: transparent; color: {TEXT_DISABLED};
        border: none; border-radius: 4px; padding: 3px 3px;
    }}
    QToolButton#crumbSep:hover {{ background: {HOVER}; color: {TEXT_PRIMARY}; }}
    QToolButton#crumbSep::menu-indicator {{ image: none; width: 0; }}
    QLabel#experimentalBadge {{
        background: {_FILL_WARNING_25}; color: {WARNING};
        border: none; border-radius: 4px;
        padding: 1px 5px; font-size: 10px; font-weight: 600;
    }}
    QFrame#folderPicker {{
        background: {POPUP}; border: 1px solid {SEP}; border-radius: 10px;
    }}
    QLineEdit#folderPickerField {{
        background: {WELL}; border: 1px solid {BTN_BORDER};
        border-radius: {_R}px; padding: 4px 8px; color: {TEXT_PRIMARY};
    }}
    QListWidget#folderPickerList {{
        background: transparent; border: none; outline: none; color: {TEXT_PRIMARY};
    }}
    QListWidget#folderPickerList::item {{ padding: 4px 6px; border-radius: 5px; }}
    QListWidget#folderPickerList::item:selected {{ background: {ACCENT}; color: {ACCENT_ON}; }}
    QListWidget#folderPickerList::item:hover {{ background: {HOVER}; }}
    QLabel#folderPickerMore {{ color: {TEXT_SECONDARY}; font-size: 11px; padding: 0 4px 2px; }}
    QLabel#breadcrumbMuted {{ color: {TEXT_SECONDARY}; font-size: 13px; }}
    QFrame#viewSwitch {{
        background: {WELL};
        border: none;
        border-radius: {_R2}px;
    }}
    QToolButton#sortButton {{
        background: transparent; color: {TEXT_SECONDARY};
        border: none; border-radius: {_R}px; padding: 0 6px;
        min-height: 28px; max-height: 28px; font-size: 13px;
    }}
    QToolButton#sortButton:hover {{ background: {HOVER}; color: {TEXT_PRIMARY}; }}
    QToolButton#sortButton::menu-indicator {{ image: none; width: 0; }}
    QToolButton#locateButton {{
        background: transparent;
        border: none; border-radius: {_R}px; padding: 0;
        min-width: 24px; max-width: 24px; min-height: 24px; max-height: 24px;
    }}
    QToolButton#locateButton:hover {{ background: {HOVER}; }}
    QToolButton#viewButton {{
        background: transparent; color: {TEXT_SECONDARY};
        border: none; border-radius: {_R}px; padding: 0 7px;
        min-height: 22px; max-height: 22px; font-size: 12px;
    }}
    QToolButton#viewButton:hover {{ color: {TEXT_PRIMARY}; }}
    QToolButton#viewButton:checked {{
        background: {RAISED}; color: {TEXT_PRIMARY}; font-weight: 500;
        border: 1px solid {BTN_BORDER};
    }}

    /* ---- views ---- */
    QListView {{
        background: transparent; border: none; outline: none;
        selection-background-color: transparent;
    }}
    QListView::item {{ color: {TEXT_PRIMARY}; border-radius: {_R}px; }}
    QListView::item:hover {{ background: {HOVER}; }}
    QListView::item:selected {{ background: {ACCENT}; color: {ACCENT_ON}; }}

    QTableView {{
        background: transparent;
        alternate-background-color: {CONTENT_ALT};
        border: none;
        gridline-color: {SEP_SOLID};
        selection-background-color: {ACCENT};
        selection-color: {ACCENT_ON};
        outline: none;
    }}
    QHeaderView::section {{
        background: {CONTENT};
        color: {TEXT_SECONDARY};
        border: none;
        border-bottom: 1px solid {SEP};
        padding: 5px 8px;
        font-size: 11px;
        font-weight: 600;
    }}
    QHeaderView::section:hover {{ color: {TEXT_PRIMARY}; }}
    QTableView QTableCornerButton::section {{ background: {CONTENT}; border: none; }}

    /* ---- preview panel ---- */
    QFrame#previewPanel {{
        background: {INSPECTOR};
        border-bottom-right-radius: {_INNER_RADIUS}px;
    }}
    QLabel#previewTitle {{ font-size: 15px; font-weight: 600; }}
    QLabel#previewSub {{ color: {TEXT_SECONDARY}; font-size: 12px; }}
    QLabel#previewHint {{ color: {TEXT_SECONDARY}; font-size: 13px; }}
    QToolButton#previewAction {{
        background: transparent;
        border: none;
        border-radius: {_R}px;
        color: {TEXT_SECONDARY};
        min-width: 26px; max-width: 26px; min-height: 26px; max-height: 26px;
        padding: 0;
    }}
    QToolButton#previewAction:hover {{ background: {HOVER}; color: {TEXT_PRIMARY}; }}
    QToolButton#previewAction:disabled {{ color: {TEXT_DISABLED}; }}
    QToolButton#detailsToggle {{
        background: transparent; border: none; padding: 2px 4px 2px 0;
        color: {TEXT_SECONDARY}; font-size: 12px; font-weight: 600;
    }}
    QToolButton#detailsToggle:hover {{ color: {TEXT_PRIMARY}; background: transparent; }}
    QLabel#detailsKey {{ color: {TEXT_SECONDARY}; font-size: 12px; }}
    QLabel#detailsValue {{ color: {TEXT_PRIMARY}; font-size: 12px; }}
    QWidget#imageStage {{ background: {MEDIA_BG}; border-radius: 8px; }}
    QGraphicsView#imageViewer {{ background: transparent; border: none; }}
    /* on-image floating controls: always dark glass, over any picture */
    QFrame#stageControls {{
        background: rgba(20, 22, 25, 0.80);
        border: 1px solid rgba(255, 255, 255, 0.10);
        border-radius: 10px;
    }}
    QToolButton#stageZoom {{
        background: transparent; border: none; border-radius: 6px; padding: 4px;
    }}
    QToolButton#stageZoom:hover {{ background: rgba(255, 255, 255, 0.14); }}
    QLabel#stageZoomVal {{ color: #E9EDF0; font-size: 11px; padding: 0 4px; }}
    QLabel#stageDivider {{ color: rgba(255, 255, 255, 0.18); }}
    QToolButton#stageNav {{
        background: rgba(0, 0, 0, 0.45);
        border: none;
        border-radius: 15px;
        padding: 0;
    }}
    QToolButton#stageNav:hover {{ background: rgba(0, 0, 0, 0.65); }}

    /* the extraction sheet */
    QFrame#sheetCard {{
        background: {POPUP}; border: 1px solid {SEP}; border-radius: 12px;
    }}
    QLabel#sheetTitle {{ color: {TEXT_PRIMARY}; font-size: 15px; font-weight: 600; }}
    QLabel#sheetText {{ color: {TEXT_SECONDARY}; font-size: 12px; }}
    QLabel#sheetLabel {{ color: {TEXT_SECONDARY}; font-size: 12px; font-weight: 600; }}
    QFrame#sheetPath {{
        background: {WELL}; border: 1px solid {BTN_BORDER}; border-radius: {_R}px;
        min-height: 28px; max-height: 28px;
    }}
    QLabel#sheetPathText {{ color: {TEXT_PRIMARY}; font-size: 13px; }}
    QToolButton#progressRing {{ background: transparent; border: none; padding: 0; }}

    /* Quick Look: one file large, on a dark card over the window */
    QFrame#quickLookCard {{
        background: #151719; border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 12px;
    }}
    QFrame#quickLookHead {{
        background: transparent; border: none;
        border-bottom: 1px solid rgba(255, 255, 255, 0.08);
        min-height: 48px; max-height: 48px;
    }}
    QLabel#quickLookTitle {{ color: #EEF1F3; font-size: 14px; font-weight: 600; }}
    QLabel#quickLookSub {{ color: #9AA4AC; font-size: 11px; }}
    QToolButton#quickLookButton {{
        background: transparent; border: none; border-radius: 6px; padding: 4px;
    }}
    QToolButton#quickLookButton:hover {{ background: rgba(255, 255, 255, 0.12); }}
    QWidget#quickLookBody {{ background: transparent; }}

    /* video and slideshow controls: the same dark glass */
    QFrame#slideshowBar {{
        background: rgba(30, 32, 35, 0.88);
        border: 1px solid rgba(255, 255, 255, 0.10);
        border-radius: 12px;
    }}
    QFrame#videoControls {{
        background: rgba(20, 22, 25, 0.80);
        border: 1px solid rgba(255, 255, 255, 0.10);
        border-radius: 10px;
    }}
    QToolButton#videoBtn {{
        background: transparent; border: none; border-radius: 6px; padding: 4px;
    }}
    QToolButton#videoBtn:hover {{ background: rgba(255, 255, 255, 0.14); }}
    QScrollArea#videoStage {{ background: transparent; border: none; }}
    QScrollArea#videoStage > QWidget {{ background: transparent; }}
    QLabel#videoTime {{ color: #E9EDF0; font-family: "{MONO_FAMILY}"; font-size: 11px; }}
    QSlider#videoSeek {{ min-height: 18px; }}
    QSlider#videoSeek::groove:horizontal {{
        height: 4px; border-radius: 2px; background: rgba(255, 255, 255, 0.22);
    }}
    QSlider#videoSeek::sub-page:horizontal {{
        height: 4px; border-radius: 2px; background: {ACCENT};
    }}
    QSlider#videoSeek::handle:horizontal {{
        width: 12px; height: 12px; margin: -4px 0; border-radius: 6px;
        background: #FFFFFF; border: none;
    }}

    /* ---- file-panel status strip ---- */
    QFrame#panelStatus {{
        background: {WIN};
        border-top: 1px solid {SEP};
    }}
    QFrame#panelStatus QLabel {{ color: {TEXT_SECONDARY}; font-size: 11px; }}
    QSlider#tileSlider {{ min-height: 20px; max-height: 20px; background: transparent; }}
    QSlider#tileSlider::groove:horizontal {{
        height: 4px; border-radius: 2px; background: {BORDER_STRONG};
    }}
    QSlider#tileSlider::handle:horizontal {{
        width: 12px; height: 12px; margin: -4px 0; border-radius: 6px;
        background: #FFFFFF; border: none;
    }}
    QLabel#statusDivider {{ color: {TEXT_DISABLED}; }}

    /* ---- shared controls ---- */
    QPushButton {{
        background: {RAISED};
        color: {TEXT_PRIMARY};
        border: 1px solid {BTN_BORDER};
        border-radius: {_R}px;
        padding: 0 12px;
        min-height: 28px;
        font-size: 13px; font-weight: 500;
    }}
    QPushButton:hover {{ background: {RAISED_HOVER}; }}
    QPushButton:pressed {{ background: {PRESSED}; }}
    QPushButton:disabled {{ color: {TEXT_DISABLED}; }}
    QPushButton::menu-indicator {{ subcontrol-position: right center; right: 8px; }}
    QPushButton#primaryAction {{
        background: {ACCENT}; color: {ACCENT_ON}; border: 1px solid transparent;
    }}
    QPushButton#primaryAction:hover {{ background: {ACCENT_HOVER}; }}
    QPushButton#primaryAction:pressed {{ background: {ACCENT_PRESSED}; }}
    QPushButton#primaryAction:disabled {{
        background: {RAISED}; color: {TEXT_DISABLED}; border-color: {BTN_BORDER};
    }}

    QToolButton {{
        background: transparent; color: {TEXT_PRIMARY};
        border: none; border-radius: {_R}px; padding: 4px 8px;
    }}
    QToolButton:hover {{ background: {HOVER}; }}
    QToolButton:pressed {{ background: {HOVER_STRONG}; }}
    QToolButton:disabled {{ color: {TEXT_DISABLED}; }}

    QPlainTextEdit, QTextEdit {{
        background: {WELL};
        color: {TEXT_PRIMARY};
        border: 1px solid {SEP};
        border-radius: 8px;
        selection-background-color: {ACCENT};
        selection-color: {ACCENT_ON};
    }}
    QLineEdit {{
        background: {WELL};
        color: {TEXT_PRIMARY};
        border: 1px solid {BTN_BORDER};
        border-radius: {_R}px;
        padding: 3px 8px;
        selection-background-color: {ACCENT};
        selection-color: {ACCENT_ON};
    }}
    QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border-color: {ACCENT}; }}

    QComboBox {{
        background: {RAISED};
        color: {TEXT_PRIMARY};
        border: 1px solid {BTN_BORDER};
        border-radius: {_R}px;
        padding: 3px 10px;
        min-height: 22px;
    }}
    QComboBox:hover {{ background: {RAISED_HOVER}; }}
    QComboBox:focus {{ border-color: {ACCENT}; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox QAbstractItemView {{
        background: {POPUP};
        color: {TEXT_PRIMARY};
        border: 1px solid {SEP};
        border-radius: 8px;
        selection-background-color: {ACCENT};
        selection-color: {ACCENT_ON};
        outline: none;
    }}
    QLabel#audioTitle {{ color: {TEXT_PRIMARY}; font-size: 15px; font-weight: 600; }}
    QLabel#audioArtist {{ color: {TEXT_SECONDARY}; font-size: 12px; }}
    QLabel#fullscreenToast {{
        background: rgba(30, 32, 35, 0.88); color: #E9EDF0;
        border: 1px solid rgba(255, 255, 255, 0.10); border-radius: 14px;
        padding: 6px 14px; font-size: 12px;
    }}
    QLabel#aboutName {{ color: {TEXT_PRIMARY}; font-size: 20px; font-weight: 600; }}
    QLabel#settingsSection {{ color: {TEXT_SECONDARY}; font-size: 12px; font-weight: 600; }}
    QLabel#shortcutKeys {{
        color: {TEXT_PRIMARY}; background: {HOVER}; border-radius: 4px;
        padding: 1px 6px; font-size: 12px;
    }}
    QLabel#settingsField {{ color: {TEXT_SECONDARY}; font-size: 13px; }}
    QLabel#settingsHint {{ color: {TEXT_SECONDARY}; font-size: 11px; }}
    QFrame#settingsDivider {{ background: {SEP}; border: none; }}
    QScrollArea#settingsScroll QComboBox {{ min-height: 22px; }}
    QScrollArea#settingsScroll QLineEdit#dialogField {{ min-height: 28px; padding: 0 8px; }}
    QScrollArea#settingsScroll QLineEdit#dialogField:disabled {{ color: {TEXT_DISABLED}; }}
    QFrame#settingsInfo {{
        background: {_FILL_ACCENT_07};
        border: 1px solid {_FILL_ACCENT_18};
        border-radius: 8px;
    }}
    QLabel#settingsInfoText {{ color: {TEXT_PRIMARY}; font-size: 12px; background: transparent; }}
    QSpinBox#dialogSpin {{
        background: {RAISED};
        border: 1px solid {BTN_BORDER};
        border-radius: {_R}px; min-height: 28px; padding: 0;
        color: {TEXT_PRIMARY};
        selection-background-color: {ACCENT}; selection-color: {ACCENT_ON};
    }}
    QSpinBox#dialogSpin::up-button, QSpinBox#dialogSpin::down-button {{
        width: 0; border: none; image: none;
    }}
    QSpinBox#dialogSpin:focus {{ border: 1px solid {ACCENT}; }}
    QScrollArea#settingsScroll {{ background: transparent; border: none; }}
    /* rendered HTML on white paper (pages assume a light background); */
    /* rendered Markdown in the app's own colours */
    QTextBrowser#htmlPage {{
        background: #FFFFFF; color: #1B1F23; border: 1px solid {SEP}; border-radius: 8px;
        selection-background-color: #B3D7FF; selection-color: #1B1F23;
    }}
    QFrame#findBar {{
        background: {POPUP}; border: 1px solid {SEP}; border-radius: 8px;
    }}
    QLineEdit#findField {{
        background: transparent; border: none; padding: 3px 4px; min-height: 22px;
    }}
    QLabel#findCount {{ color: {TEXT_SECONDARY}; font-size: 11px; padding: 0 6px; }}
    QToolButton#findButton {{ padding: 4px; border-radius: {_R}px; }}
    QTableView#csvTable {{
        background: {CONTENT}; alternate-background-color: {CONTENT_ALT};
        border: 1px solid {SEP}; border-radius: 8px; gridline-color: {SEP_SOLID};
        selection-background-color: {ACCENT}; selection-color: {ACCENT_ON};
    }}
    QTableView#csvTable QHeaderView::section {{
        background: {WELL}; border: none; border-right: 1px solid {SEP_SOLID};
        border-bottom: 1px solid {SEP_SOLID}; padding: 3px 8px; font-weight: 600;
    }}
    QTableView#csvTable QTableCornerButton::section {{ background: {WELL}; border: none; }}
    QTabWidget#sheetTabs {{ background: {CONTENT}; border-radius: 8px; }}
    QTabWidget#sheetTabs QTabBar {{ background: transparent; }}
    QTabWidget#sheetTabs::pane {{ border: none; }}
    QTabWidget#sheetTabs::tab-bar {{ left: 0; }}
    QTabWidget#sheetTabs QTabBar::tab {{
        background: transparent; color: {TEXT_SECONDARY}; border: none;
        border-radius: 5px; padding: 3px 10px; margin: 3px 2px;
    }}
    QTabWidget#sheetTabs QTabBar::tab:hover {{ color: {TEXT_PRIMARY}; }}
    QTabWidget#sheetTabs QTabBar::tab:selected {{
        color: {TEXT_PRIMARY}; background: {RAISED}; border: 1px solid {BTN_BORDER};
    }}
    QLabel#sheetNote {{ color: {TEXT_SECONDARY}; font-size: 11px; padding: 4px 8px; }}
    QTextBrowser#markdownPage {{
        background: {CONTENT}; color: {TEXT_PRIMARY}; border: 1px solid {SEP};
        border-radius: 8px;
        selection-background-color: {ACCENT}; selection-color: {ACCENT_ON};
    }}
    QScrollArea#settingsScroll > QWidget > QWidget {{ background: transparent; }}
    QLabel#colorHex {{ color: {TEXT_SECONDARY}; font-family: "{MONO_FAMILY}"; font-size: 11px; }}
    QPushButton#colorSwatch {{ padding: 0; min-height: 22px; }}
    QCheckBox {{ color: {TEXT_PRIMARY}; font-size: 13px; spacing: 8px; }}
    QRadioButton {{ color: {TEXT_PRIMARY}; font-size: 13px; spacing: 8px; }}

    QProgressBar {{
        background: {WELL};
        border: none;
        border-radius: 2px;
        min-height: 4px;
        max-height: 4px;
        text-align: center;
        color: transparent;
    }}
    QProgressBar::chunk {{ background: {ACCENT}; border-radius: 2px; }}
    QProgressBar#loadingBar {{ min-height: 4px; }}
    QProgressBar#extractBar {{ min-height: 6px; max-height: 6px; border-radius: 3px; }}
    QProgressBar#extractBar::chunk {{ border-radius: 3px; }}
    QToolButton#archiveLock {{
        background: transparent; border: none; border-radius: 4px; padding: 1px;
        min-width: 20px; min-height: 20px;
    }}
    QToolButton#archiveLock:hover {{ background: {HOVER}; }}
    QWidget#busyOverlay {{ background: {SCRIM_SOFT}; }}
    QFrame#busyCard {{
        background: {POPUP};
        border: 1px solid {SEP};
        border-radius: 12px;
    }}
    QLabel#busyTitle {{
        color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600; background: transparent;
    }}
    QLabel#busyDetail {{ color: {TEXT_SECONDARY}; font-size: 11px; background: transparent; }}
    QFrame#extractCard {{
        background: {WELL};
        border: none;
        border-radius: 8px;
    }}
    QLabel#extractState {{ color: {TEXT_SECONDARY}; font-size: 11px; background: transparent; }}
    QLabel#extractFile {{ color: {TEXT_PRIMARY}; font-size: 13px; background: transparent; }}
    QLabel#extractNumbers {{ color: {TEXT_SECONDARY}; font-size: 11px; background: transparent; }}
    QLabel#extractValue {{ color: {TEXT_PRIMARY}; font-size: 13px; }}

    QMenuBar {{ background: transparent; color: {TEXT_PRIMARY}; }}
    QMenuBar::item:selected {{ background: {HOVER_STRONG}; border-radius: 5px; }}
    QMenu {{
        background: {POPUP};
        color: {TEXT_PRIMARY};
        border: 1px solid {SEP};
        border-radius: 8px;
        padding: 4px;
    }}
    QMenu::item {{ padding: 4px 22px 4px 10px; border-radius: 5px; }}
    QMenu::item:selected {{ background: {ACCENT}; color: {ACCENT_ON}; }}
    QMenu::item:disabled {{ color: {TEXT_DISABLED}; }}
    QMenu::separator {{ height: 1px; background: {SEP}; margin: 4px 8px; }}

    QToolTip {{
        background: {POPUP}; color: {TEXT_PRIMARY};
        border: 1px solid {SEP}; padding: 4px 8px;
    }}

    QSplitter::handle {{ background: {SEP}; }}
    QSplitter::handle:horizontal {{ width: 1px; }}
    QSplitter::handle:hover {{ background: {ACCENT}; }}

    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
    QScrollBar::handle:vertical {{
        background: {BORDER_STRONG}; min-height: 40px; border-radius: 3px; margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {BORDER_STRONG}; min-width: 40px; border-radius: 3px; margin: 2px;
    }}
    QScrollBar::handle:hover {{ background: {SCROLL_HOVER}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    """


def stylesheet() -> str:
    """Build the full QSS string from the current palette tokens."""
    tokens = dict(vars(palette))  # all palette module globals, read live
    tokens["_R"] = 4 if sys.platform == "win32" else 6
    tokens["_R2"] = 6 if sys.platform == "win32" else 8
    # A real macOS window: the system rounds and outlines it, and on Windows
    # the system rounds the frameless window too (ui/win_frame.py). Linux
    # draws a frameless window with its own rounded edge.
    mac = sys.platform == "darwin"
    system_frame = mac or sys.platform == "win32"
    tokens["_MAIN_RADIUS"] = 0 if system_frame else palette._WINDOW_RADIUS
    # Inside the window's 1px border: the corners of the toolbar, the close
    # button and the preview sit on that border's inner curve.
    tokens["_INNER_RADIUS"] = max(0, tokens["_MAIN_RADIUS"] - 1)
    tokens["_ROOT_BORDER"] = "none" if system_frame else f"1px solid {palette.SEP}"
    tokens["_FILL_ACCENT_18"] = palette._rgba(palette.ACCENT, 0.18)
    tokens["_FILL_ACCENT_07"] = palette._rgba(palette.ACCENT, 0.07)
    tokens["_FILL_WARNING_14"] = palette._rgba(palette.WARNING, 0.14)
    tokens["_FILL_WARNING_25"] = palette._rgba(palette.WARNING, 0.25)
    tokens["_FILL_WARNING_35"] = palette._rgba(palette.WARNING, 0.35)
    return _TEMPLATE.format(**tokens)
