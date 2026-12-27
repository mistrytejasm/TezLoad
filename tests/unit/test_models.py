from tezload.core.models import Credentials, Download, RequestContext, Status, can_change


def test_status_rules():
    assert can_change(Status.PAUSED, Status.QUEUED)
    assert can_change(Status.DOWNLOADING, Status.MERGING)
    assert not can_change(Status.COMPLETED, Status.DOWNLOADING)
    assert not can_change(Status.FAILED, Status.COMPLETED)


def test_repr_hides_secrets():
    context = RequestContext(
        cookies=[{"value": "SECRET"}], credentials=Credentials("raj", "SECRET")
    )
    download = Download("https://e.com/a?token=SECRET", "a", "C:/x")
    assert "SECRET" not in repr(context) + repr(context.credentials) + repr(download)
