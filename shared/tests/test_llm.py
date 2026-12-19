from jump_shared import llm


def test_unknown_or_removed_provider_falls_back_to_mock(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert llm.get_llm(force="asi1").name == "mock"
    assert llm.get_llm(force="mock").structured("s", "u", llm.BaseModel) is None


def test_no_asi_provider_class():
    assert not hasattr(llm, "ASI1LLM")
