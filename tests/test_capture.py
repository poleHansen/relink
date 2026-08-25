from relink.kernel.services import build_capture


def test_build_capture_preserves_source_and_links_object():
    captured = build_capture(
        subject_id="default",
        content="我想做一个个人认知助手",
        kind="idea",
        namespace="personal",
        source_type="message",
        external_id="session-1:message-1",
    )

    assert captured.source.raw_content == "我想做一个个人认知助手"
    assert captured.source.external_id == "session-1:message-1"
    assert captured.object.subject_id == "default"
    assert captured.object.kind == "idea"
    assert captured.object.namespace == "personal"
    assert captured.object.content == "我想做一个个人认知助手"
    assert captured.object.source_id == captured.source.id
