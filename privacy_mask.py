from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, Iterable, Mapping, TYPE_CHECKING

if TYPE_CHECKING:
    from presidio_analyzer import AnalyzerEngine

try:
    from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
    from presidio_analyzer.nlp_engine import NlpEngineProvider
    from presidio_anonymizer import AnonymizerEngine
    from presidio_anonymizer.entities import OperatorConfig
except ModuleNotFoundError as error:
    missing_module = error.name or ""
    optional_modules = ("spacy", "presidio_analyzer", "presidio_anonymizer")
    if not any(
        missing_module == module or missing_module.startswith(f"{module}.")
        for module in optional_modules
    ):
        raise
    _PRESIDIO_AVAILABLE = False
else:
    _PRESIDIO_AVAILABLE = True


BASE_DIR = Path(__file__).resolve().parent
SAMPLE_CASE_PATH = BASE_DIR / "sample_data" / "case_cb_204.json"
SAMPLE_PHONE = "+91 9876543210"
REPLACEMENTS = {
    "PERSON": "[PATIENT_NAME_MASKED]",
    "PHONE_NUMBER": "[PHONE_NUMBER_MASKED]",
    "POLICY_ID": "[POLICY_ID_MASKED]",
}
PHONE_PATTERN = r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)"


def create_analyzer(sensitive_values: Mapping[str, Iterable[str]]) -> AnalyzerEngine:
    if not _PRESIDIO_AVAILABLE:
        raise ModuleNotFoundError("spaCy is required to create a Presidio analyzer.", name="spacy")

    provider = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
        }
    )
    analyzer = AnalyzerEngine(nlp_engine=provider.create_engine(), supported_languages=["en"])
    analyzer.registry.add_recognizer(
        PatternRecognizer(
            supported_entity="PHONE_NUMBER",
            supported_language="en",
            patterns=[Pattern(name="india_mobile", regex=PHONE_PATTERN, score=0.9)],
        )
    )

    for entity, values in sensitive_values.items():
        patterns = [
            Pattern(
                name=f"known_{entity.lower()}_{index}",
                regex=rf"(?<!\w){re.escape(value)}(?!\w)",
                score=1.0,
            )
            for index, value in enumerate(values)
            if value
        ]
        if patterns:
            analyzer.registry.add_recognizer(
                PatternRecognizer(
                    supported_entity=entity,
                    supported_language="en",
                    patterns=patterns,
                )
            )

    return analyzer


def mask_sensitive_text(text: str, analyzer: AnalyzerEngine) -> str:
    findings = analyzer.analyze(text=text, language="en")
    operators = {
        "DEFAULT": OperatorConfig("replace", {"new_value": "[SENSITIVE_DATA_MASKED]"}),
        **{
            entity: OperatorConfig("replace", {"new_value": replacement})
            for entity, replacement in REPLACEMENTS.items()
        },
    }
    return AnonymizerEngine().anonymize(
        text=text,
        analyzer_results=findings,
        operators=operators,
    ).text


def _fallback_mask_text(text: str, name: str, policy_number: str) -> str:
    for value, replacement in (
        (name, REPLACEMENTS["PERSON"]),
        (policy_number, REPLACEMENTS["POLICY_ID"]),
    ):
        if value:
            text = re.sub(
                rf"(?<!\w){re.escape(value)}(?!\w)",
                replacement,
                text,
                flags=re.IGNORECASE,
            )
    return text


def safe_mask_text(text: str, name: str, policy_number: str) -> str:
    if not _PRESIDIO_AVAILABLE:
        return _fallback_mask_text(text, name, policy_number)

    sensitive_values = {
        "PERSON": [name] if name else [],
        "POLICY_ID": [policy_number] if policy_number else [],
    }

    try:
        analyzer = create_analyzer(sensitive_values)
        return mask_sensitive_text(text, analyzer)
    except ImportError as error:
        missing_module = getattr(error, "name", None)
        if missing_module not in {"spacy", "en_core_web_sm"} and not (
            isinstance(missing_module, str) and missing_module.startswith("spacy.")
        ):
            raise
    except OSError as error:
        if "Can't find model 'en_core_web_sm'" not in str(error):
            raise

    return _fallback_mask_text(text, name, policy_number)


def run_local_test() -> None:
    with SAMPLE_CASE_PATH.open(encoding="utf-8") as sample_file:
        policyholder = json.load(sample_file)["policyholder"]

    sensitive_values = {
        "PERSON": [policyholder["name"]],
        "PHONE_NUMBER": [SAMPLE_PHONE],
        "POLICY_ID": [policyholder["policy_number"]],
    }
    sample = (
        f"Patient {policyholder['name']} can be reached at {SAMPLE_PHONE} "
        f"under policy {policyholder['policy_number']}."
    )
    masked = mask_sensitive_text(sample, create_analyzer(sensitive_values))

    for entity, replacement in REPLACEMENTS.items():
        assert replacement in masked, f"{entity} was not masked."
    for value in (policyholder["name"], SAMPLE_PHONE, policyholder["policy_number"]):
        assert value not in masked, "A sensitive sample value remained unmasked."

    print("Local Presidio masking test passed:")
    print(masked)


if __name__ == "__main__":
    run_local_test()
