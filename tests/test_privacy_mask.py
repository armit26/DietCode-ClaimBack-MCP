import pytest

import privacy_mask


def test_safe_mask_text_uses_presidio_when_available(monkeypatch):
    analyzer = object()
    analyzer_inputs = []
    masking_inputs = []

    def create_analyzer(sensitive_values):
        analyzer_inputs.append(sensitive_values)
        return analyzer

    def mask_sensitive_text(text, actual_analyzer):
        masking_inputs.append((text, actual_analyzer))
        return "masked by Presidio"

    monkeypatch.setattr(privacy_mask, "create_analyzer", create_analyzer)
    monkeypatch.setattr(privacy_mask, "mask_sensitive_text", mask_sensitive_text)

    result = privacy_mask.safe_mask_text("Ada's policy is POL-123.", "Ada", "POL-123")

    assert result == "masked by Presidio"
    assert analyzer_inputs == [{"PERSON": ["Ada"], "POLICY_ID": ["POL-123"]}]
    assert masking_inputs == [("Ada's policy is POL-123.", analyzer)]


@pytest.mark.parametrize(
    "error",
    [
        ModuleNotFoundError("No module named 'spacy'", name="spacy"),
        OSError("Can't find model 'en_core_web_sm'."),
    ],
)
def test_safe_mask_text_falls_back_when_spacy_is_unavailable(monkeypatch, error):
    def create_analyzer(_sensitive_values):
        raise error

    monkeypatch.setattr(privacy_mask, "create_analyzer", create_analyzer)

    result = privacy_mask.safe_mask_text(
        "Patient ADA LOVELACE has policy POL-123; ADA LOVELACEs is not the same name.",
        "Ada Lovelace",
        "POL-123",
    )

    assert result == (
        "Patient [PATIENT_NAME_MASKED] has policy [POLICY_ID_MASKED]; "
        "ADA LOVELACEs is not the same name."
    )


def test_safe_mask_text_uses_fallback_when_presidio_cannot_import_spacy(monkeypatch):
    monkeypatch.setattr(privacy_mask, "_PRESIDIO_AVAILABLE", False)

    result = privacy_mask.safe_mask_text(
        "Patient Ada Lovelace has policy POL-123.",
        "Ada Lovelace",
        "POL-123",
    )

    assert result == "Patient [PATIENT_NAME_MASKED] has policy [POLICY_ID_MASKED]."


def test_module_import_falls_back_when_presidio_is_not_installed(monkeypatch):
    original_import = __import__

    def import_without_presidio(name, *args, **kwargs):
        if name == "presidio_analyzer":
            raise ModuleNotFoundError(
                "No module named 'presidio_analyzer'", name="presidio_analyzer"
            )
        return original_import(name, *args, **kwargs)

    try:
        monkeypatch.setattr("builtins.__import__", import_without_presidio)
        reloaded = __import__("importlib").reload(privacy_mask)
        assert reloaded._PRESIDIO_AVAILABLE is False
        assert reloaded.safe_mask_text(
            "Patient Ada Lovelace has policy POL-123.",
            "Ada Lovelace",
            "POL-123",
        ) == "Patient [PATIENT_NAME_MASKED] has policy [POLICY_ID_MASKED]."
    finally:
        monkeypatch.undo()
        __import__("importlib").reload(privacy_mask)


def test_safe_mask_text_reraises_unrelated_import_errors(monkeypatch):
    def create_analyzer(_sensitive_values):
        raise ModuleNotFoundError("No module named 'other_package'", name="other_package")

    monkeypatch.setattr(privacy_mask, "create_analyzer", create_analyzer)

    with pytest.raises(ModuleNotFoundError, match="other_package"):
        privacy_mask.safe_mask_text("Ada's policy is POL-123.", "Ada", "POL-123")
