from __future__ import annotations

# Central stylesheet for the main dashboard.  Kept separate so UI structure
# changes do not require editing a 100-line string inside the builder.
DASHBOARD_STYLE = """
        QWidget#CentralRoot { background: #f5f8fc; }
        QFrame#Sidebar {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #071d38, stop:0.55 #07325f, stop:1 #052748);
            border-right: 1px solid #0f3b6a;
        }
        QLabel#BrandTitle { color: #ffffff; font-size: 15.0pt; font-weight: 900; letter-spacing: 1px; }
        QLabel#SidebarVersion { color: #d7e7fb; font-size: 8.5pt; }
        QLabel#SidebarCopyright { color: #9fb7d4; font-size: 7.4pt; }
        QPushButton#NavButton {
            background: transparent;
            border: 1px solid transparent;
            border-radius: 10px;
            color: #f4f8ff;
            text-align: left;
            padding: 9px 13px;
            font-size: 10.2pt;
            font-weight: 760;
        }
        QPushButton#NavButton:hover { background: rgba(255,255,255,0.09); border-color: rgba(255,255,255,0.08); }
        QPushButton#NavButton:checked {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1264d6, stop:1 #2c83ed);
            border: 1px solid #3b8df1;
            color: #ffffff;
        }
        QFrame#ContentPane { background: #f8fbff; }
        QFrame#WorkspaceFrame { background: transparent; border: 0; }
        QLabel#HeroTitle { color: #0b1629; font-size: 18.0pt; font-weight: 900; }
        QLabel#HeroSubtitle { color: #56657a; font-size: 9.3pt; }
        QLabel#SectionTitle { color: #101827; font-size: 10.7pt; font-weight: 850; }
        QLabel#TinyHint { color: #708096; font-size: 8.5pt; }
        QPushButton#HeaderSettingsButton {
            background: #ffffff; border: 1px solid #cdd7e5; border-radius: 9px;
            padding: 7px 12px; color: #334155; font-size: 8.5pt; font-weight: 760;
        }
        QPushButton#HeaderSettingsButton:hover { background: #f4f8ff; border-color: #9eb6d3; }
        QFrame#NoticeStripContainer { background: transparent; border: 0; }
        QFrame#NoticeBanner { background: #ffffff; border: 1px solid #d6dfeb; border-radius: 10px; }
        QFrame#UpdateBanner { background: #ffffff; border: 1px solid #d6dfeb; border-radius: 10px; }
        QLabel#NoticeTitle { color: #1768d7; font-size: 8.7pt; font-weight: 900; }
        QLabel#NoticeText { color: #46566c; font-size: 8.0pt; }
        QLabel#UpdateTitle { color: #02a77f; font-size: 8.7pt; font-weight: 900; }
        QLabel#UpdateText { color: #46566c; font-size: 8.0pt; }
        QLabel#UpdateVersion { color: #718096; font-size: 7.5pt; }
        QPushButton#PrimaryButton {
            background: #1768d7; border: 1px solid #1768d7; border-radius: 8px;
            padding: 6px 10px; color: #ffffff; font-weight: 820; font-size: 7.9pt;
        }
        QPushButton#PrimaryButton:hover { background: #0e55bb; border-color: #0e55bb; }
        QPushButton#SecondaryButton {
            background: #ffffff; border: 1px solid #d2dce9; border-radius: 8px;
            padding: 6px 9px; color: #39485d; font-weight: 700; font-size: 7.8pt;
        }
        QPushButton#SecondaryButton:hover { background: #f5f8fc; border-color: #aebdd0; }
        QPushButton#BannerTextButton {
            background: transparent; border: 0; color: #1768d7; font-size: 7.7pt; font-weight: 820; padding: 3px 4px;
        }
        QPushButton#BannerTextButton:hover { text-decoration: underline; }
        QPushButton#BannerIconButton {
            background: transparent; border: 0; color: #64748b; font-size: 11pt; font-weight: 800; padding: 2px;
        }
        QPushButton#BannerIconButton:hover { color: #1768d7; }
        QPushButton#MonitorButton {
            background: #ffffff; border: 1px solid #d5deea; border-radius: 9px;
            padding: 4px 6px; color: #1f2937; font-weight: 800;
            min-width: 82px; min-height: 48px;
        }
        QPushButton#MonitorButton:hover { background: #f6faff; border-color: #1768e8; }
        QScrollArea#PageScrollArea { background: transparent; border: 0; }
        QScrollArea#PageScrollArea > QWidget > QWidget { background: transparent; }
        QLabel#PageBanner {
            background: #f3f7fc; border: 1px solid #d8e2ef; border-radius: 10px;
            color: #4b5d73; padding: 8px 10px; font-size: 8.1pt;
        }
        QFrame#FooterTipFrame { background: #ffffff; border: 1px solid #d7e1ed; border-radius: 11px; }
        QLabel#FooterFeatureIcon {
            background: #eef6ff; border: 1px dashed #1768e8; border-radius: 10px;
            color: #1768e8; font-size: 20pt; font-weight: 900;
        }
        QLabel#FooterFeatureTitle { color: #111827; font-size: 10.8pt; font-weight: 900; }
        QLabel#FooterFeatureDesc { color: #4f5f73; font-size: 8.0pt; }
        QLabel#FooterProgressDots { color: #1768e8; font-size: 9pt; }
        QFrame#StorageFooter { background: transparent; border-top: 1px solid #dce4ee; }
        QLabel#StorageLabel { color: #49596e; font-size: 7.8pt; }
        QPushButton#StorageButton {
            background: #ffffff; border: 1px solid #d2dce9; border-radius: 8px;
            padding: 6px 10px; color: #39485d; font-size: 7.7pt; font-weight: 740;
        }
        QPushButton#StorageButton:hover { background: #f5f8fc; border-color: #aebdd0; }
        QComboBox {
            background: #ffffff; border: 1px solid #d7dee7; border-radius: 9px;
            padding: 4px 7px; min-height: 15px; color: #1f2937; font-size: 8.0pt;
        }
        """

__all__ = ["DASHBOARD_STYLE"]
