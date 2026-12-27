"""Draws the main windows to build/screens, so that a person can look at them.

python -m tests.ui.screenshots          all pictures, at 100% and 200%, light and dark
"""

import os
import random
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[2] / "build" / "screens"
LOOKS = [("light", "en"), ("dark", "en"), ("light", "hi"), ("dark", "gu")]


def draw(scale: str) -> None:
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtGui import QFontDatabase
    from PySide6.QtWidgets import QApplication

    from tests.ui.fake import MB, PLAYLIST, FakeService, make_segments, sample_downloads
    from tezload.core import events as ev
    from tezload.core.models import AfterAction, DuplicateInfo, LinkInfo, MediaFormat
    from tezload.ui import i18n, theme
    from tezload.ui.application import App
    from tezload.ui.bridge import Bridge
    from tezload.ui.questions import ask_duplicate, ask_remove
    from tezload.ui.queues_dialog import FinishDialog
    from tezload.ui.video_dialog import VideoDialog
    from tezload.ui.widgets import Question

    def wait(milliseconds: int) -> None:
        """Not QTest.qWait: that one does not let the other threads work."""
        loop = QEventLoop()
        QTimer.singleShot(milliseconds, loop.quit)
        loop.exec()

    qapp = QApplication(["screenshots"])
    qapp.setQuitOnLastWindowClosed(False)
    theme.setup(qapp)
    # The offscreen platform does not find this font collection by itself. Windows does.
    QFontDatabase.addApplicationFont(str(Path(os.environ["QT_QPA_FONTDIR"]) / "Nirmala.ttc"))
    service = FakeService(sample_downloads())
    bridge = Bridge(service)
    app = App(bridge)
    app.start()
    wait(300)
    window, control = app.window, app.control
    random.seed(1)
    total = 1430 * MB
    for step in range(200):
        done = 0.2 + 0.26 * step / 200
        speed = 11 * MB + 3 * MB * random.random() + 2 * MB * (step % 60 > 30)
        parts = tuple(make_segments(total, 8, done))
        event = ev.ProgressChanged(1, int(total * done), total, speed, 71, 8, parts)
        control.on_event(event)
    control.on_event(ev.ProgressChanged(7, 74 * MB, None, 1.4 * MB, None, 1))
    control.on_event(ev.BrowserConnected("chrome", "1.0"))
    control.model.flush()

    def save(widget, name: str) -> None:
        widget.show()
        wait(150)
        widget.grab().save(str(FOLDER / f"{name}-{look}-{language}-{scale}x.png"))

    def close(dialog) -> None:
        dialog.close()
        wait(20)

    for look, language in LOOKS:
        if scale == "2.0" and language != "en":
            continue
        # Closing the wizard brings back the saved look, so it must be the same one.
        control.settings.theme, control.settings.language = look, language
        theme.apply(look)
        i18n.set_language(language)
        window.retranslate()
        window.table.select_id(1)
        control.on_event(ev.NetworkSpeed(15.1 * 1024 * 1024))
        save(window, "main")
        window.table.select_id(6)
        save(window, "failed")

        window.open_add("https://example.com/files/movie.zip")
        dialog = window.dialogs["add"]
        dialog._open_more()
        wait(150)
        save(dialog, "add")
        found = DuplicateInfo(1, True)
        save(ask_duplicate(dialog, "movie.zip", found, lambda _: None), "duplicate")
        close(dialog)

        window.open_video("https://video.example/watch?v=1")
        dialog = window.dialogs["video"]
        save(dialog, "video")
        close(window.dialogs["video"])
        dialog = VideoDialog(control)
        dialog.show()
        dialog.show_info(PLAYLIST)
        save(dialog, "playlist")
        close(dialog)

        window.do_settings()
        dialog = window.dialogs["settings"]
        for page in ("general", "downloads", "browser", "network", "logins", "tools"):
            dialog.show_page(page)
            save(dialog, f"settings-{page}")
        close(dialog)

        window.do_wizard()
        dialog = window.dialogs["wizard"]
        for page in range(4):
            save(dialog, f"wizard{page + 1}")
            if page < 3:
                dialog._go(1)
        dialog.close()

        window.open_queues(2)
        dialog = window.dialogs["queues"]
        dialog.scheduled.setChecked(True)
        save(dialog, "queues")
        close(dialog)
        window.do_categories()
        save(window.dialogs["categories"], "categories")
        close(window.dialogs["categories"])
        window.do_batch()
        dialog = window.dialogs["batch"]
        dialog.text.setPlainText("https://example.com/photo[01-20].jpg\nhttps://example.com/a.zip")
        dialog.read()
        save(dialog, "batch")
        close(dialog)
        window.do_grabber()
        save(window.dialogs["grabber"], "grabber")
        close(window.dialogs["grabber"])
        window.do_about()
        save(window.dialogs["about"], "about")
        close(window.dialogs["about"])
        window.do_shortcuts()
        save(window.dialogs["shortcuts"], "shortcuts")
        close(window.dialogs["shortcuts"])
        window.show_progress(1)
        save(window.progress[1], "progress")
        close(window.progress[1])
        window.do_remove_all()
        question = next(q for q in window.findChildren(Question) if q.isVisible())
        save(question, "remove-all")
        close(question)
        question = ask_remove(control, [control.model.get(2).item], window)
        save(question, "remove")
        close(question)
        dialog = FinishDialog(control, AfterAction.SHUTDOWN, 42)
        save(dialog, "finish")
        close(dialog)
        info = LinkInfo(
            "https://example.com/files/holiday-photos.zip", "a.zip", MB, True, 1, "C:\\"
        )
        control.on_event(ev.ConfirmDownload(3, info))
        wait(50)
        dialog = window._question[1]
        save(dialog, "confirm")
        dialog.close_quietly()
        picture = MediaFormat("299", "video", "mp4", 1080, 1920, 60, "avc1.64", size=269 * MB)
        sound = MediaFormat("140", "audio", "m4a", audio_codec="mp4a.40.2", size=10 * MB)
        film = replace(info, url="https://example.com/watch", file_name="Holiday film")
        film = replace(film, size=279 * MB, formats=(picture, sound))
        control.on_event(ev.ConfirmDownload(3, film))
        wait(50)
        dialog = window._question[1]
        save(dialog, "confirm-video")
        dialog.close_quietly()
    app.shut_down()
    os._exit(0)  # no need to take the windows apart


def main() -> None:
    if len(sys.argv) > 1:
        draw(sys.argv[1])
        return
    FOLDER.mkdir(parents=True, exist_ok=True)
    for scale in ("1.0", "2.0"):
        with tempfile.TemporaryDirectory() as home:
            env = {
                **os.environ,
                "QT_QPA_PLATFORM": "offscreen",
                "QT_QPA_FONTDIR": str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"),
                "QT_SCALE_FACTOR": scale,
                "TEZLOAD_HOME": home,
            }
            command = [sys.executable, "-m", "tests.ui.screenshots", scale]
            subprocess.run(command, env=env, check=True)
    print(f"{len(list(FOLDER.glob('*.png')))} pictures in {FOLDER}")


if __name__ == "__main__":
    main()
