import datetime as dt
import random
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QAbstractItemModelTester

from tests.ui.fake import MB, make_download, make_segments
from tezload.core import events as ev
from tezload.core.models import Status
from tezload.ui.model import Column, DownloadModel, Filter, ids_from
from tezload.ui.table import DownloadTable


@pytest.fixture
def model(qtbot):
    result = DownloadModel()
    # Qt's own checker fails the test when the model breaks a rule of Qt.
    result.checker = QAbstractItemModelTester(
        result, QAbstractItemModelTester.FailureReportingMode.Fatal
    )
    return result


def names(model):
    return [model.index(place, 0).data() for place in range(model.rowCount())]


def progress(item_id, done, speed=1000.0, total=50 * MB):
    return ev.ProgressChanged(item_id, done, total, speed, 9, 4, tuple(make_segments(total, 4, 0)))


def test_add_change_remove(model):
    model.load([make_download(1, "b.zip"), make_download(2, "a.zip")])
    model.sort(Column.NAME)
    assert names(model) == ["a.zip", "b.zip"]
    model.apply(ev.DownloadAdded(make_download(3, "aa.zip")))
    assert model.rowCount() == 2  # collected, not shown yet
    model.flush()
    assert names(model) == ["a.zip", "aa.zip", "b.zip"]
    model.apply(ev.DownloadChanged(make_download(1, "0.zip")))
    model.apply(ev.DownloadRemoved(2))
    model.flush()
    assert names(model) == ["0.zip", "aa.zip"]
    model.apply(ev.DownloadRemoved(77))  # unknown IDs never hurt
    model.apply(ev.StatusChanged(77, Status.PAUSED))
    model.apply(progress(77, 1))
    model.flush()


def test_progress_and_status(model):
    model.load([make_download(1, status=Status.DOWNLOADING)])
    model.apply(progress(1, 25 * MB, 2 * MB))
    model.flush()
    row = model.get(1)
    assert model.index(0, Column.PROGRESS).data() == "50%"
    assert model.index(0, Column.SPEED).data() == "2.0 MB/s"
    assert model.total_speed() == 2 * MB and len(row.item.segments) == 4
    model.apply(ev.StatusChanged(1, Status.PAUSED))
    model.apply(progress(1, 26 * MB, 2 * MB))  # a late event must not show a speed again
    model.flush()
    assert model.total_speed() == 0 and model.index(0, Column.SPEED).data() == ""
    model.apply(ev.StatusChanged(1, Status.COMPLETED))
    model.flush()
    assert model.index(0, Column.PROGRESS).data() == "100%"


def test_filters(model):
    now = dt.datetime.now(dt.UTC)
    old = (now - dt.timedelta(days=60)).isoformat(timespec="seconds")
    model.load(
        [
            make_download(1, "Big Movie.mp4", category_id=4, created_at=now.isoformat()),
            make_download(2, "movie notes.pdf", status=Status.FAILED, category_id=2, queue_id=2),
            make_download(3, "old.zip", created_at=old),
        ]
    )
    for wanted, expected in (
        (Filter(text="movie"), {1, 2}),
        (Filter(text="movie big"), {1}),
        (Filter(group="failed"), {2}),
        (Filter(category_id=4), {1}),
        (Filter(queue_id=2), {2}),
        (Filter(added="today"), {1}),
        (Filter(added="older", text="old"), {3}),
        (Filter(added="week", text="zip"), set()),
    ):
        model.set_filter(wanted)
        assert set(model.view) == expected, wanted
    counts = model.counts()
    assert counts["group", "all"] == 3 and counts["group", "failed"] == 1
    assert counts["category", 4] == 1 and counts["queue", 2] == 1


def test_a_status_change_moves_a_row_out_of_the_filter(model):
    model.load([make_download(n, status=Status.PAUSED) for n in range(1, 5)])
    model.set_filter(Filter(group="paused"))
    model.apply(ev.StatusChanged(2, Status.QUEUED))
    model.flush()
    assert 2 not in model.view and len(model.view) == 3


def test_an_open_name_is_shown_from_the_link(model):
    model.load([make_download(1, "x.zip")])
    model.rows[1].item.file_name = ""
    assert names(model) == ["x.zip"]


def test_random_changes_keep_the_model_correct(model):
    """The Qt checker above looks at every step."""
    rng = random.Random(4)
    model.load([make_download(n) for n in range(1, 60)])
    for number in range(150):
        item_id = rng.randrange(1, 90)
        match rng.randrange(5):
            case 0:
                model.apply(ev.DownloadAdded(make_download(item_id, f"{rng.random()}.zip")))
            case 1:
                model.apply(ev.DownloadRemoved(item_id))
            case 2:
                model.apply(ev.StatusChanged(item_id, rng.choice(list(Status))))
            case 3:
                model.sort(rng.randrange(len(Column)), rng.choice(list(Qt.SortOrder)))
            case 4:
                model.set_filter(Filter(group=rng.choice(["all", "active", "paused"])))
        if number % 3 == 0:
            model.flush()
            assert model.view == model._wanted()
            assert all(model.place_of(i) == place for place, i in enumerate(model.view))


def test_selection_survives_big_and_small_changes(qtbot, model):
    model.load([make_download(n) for n in range(1, 101)])
    table = DownloadTable(model)
    qtbot.addWidget(table)
    table.select_id(50)
    model.sort(Column.NAME)
    assert table.selected_ids() == [50]
    model.apply(ev.DownloadRemoved(49))
    for n in range(200, 300):
        model.apply(ev.DownloadAdded(make_download(n)))
    model.flush()
    assert table.selected_ids() == [50]
    assert model.row_at(table.currentIndex().row()).item.id == 50


def test_drag_data_and_drop(qtbot, model):
    model.load([make_download(n) for n in range(1, 6)])
    table = DownloadTable(model)
    qtbot.addWidget(table)
    model.set_filter(Filter(queue_id=1))
    assert not model.can_reorder  # still sorted by date
    table.sortByColumn(Column.ORDER, Qt.SortOrder.AscendingOrder)
    assert model.can_reorder and model.view == [1, 2, 3, 4, 5]
    assert ids_from(model.mimeData([model.index(1, 0), model.index(1, 1)])) == [2]
    drops = []
    table.dropped.connect(lambda ids, before: drops.append((ids, before)))
    table.drop_ids([1, 2], 3)
    table.drop_ids([2], 2)  # onto itself: before the next one
    table.drop_ids([1], 5)
    assert drops == [([1, 2], 4), ([2], 3), ([1], None)]


def test_five_thousand_rows_are_fast(qtbot):
    model = DownloadModel()
    rng = random.Random(1)
    items = [
        make_download(n, f"{rng.random()}.zip", status=rng.choice(list(Status)))
        for n in range(1, 5001)
    ]
    table = DownloadTable(model)
    qtbot.addWidget(table)
    table.resize(1000, 600)
    table.show()

    def took(work) -> float:
        start = time.perf_counter()
        work()
        table.grab()
        return time.perf_counter() - start

    times = {
        "load": took(lambda: model.load(items)),
        "sort": took(lambda: model.sort(Column.NAME)),
        "search": took(lambda: model.set_filter(Filter(text="99"))),
        "clear": took(lambda: model.set_filter(Filter())),
        "count": took(model.counts),
    }
    print({name: f"{seconds * 1000:.0f} ms" for name, seconds in times.items()})
    assert max(times.values()) < 0.3, times
