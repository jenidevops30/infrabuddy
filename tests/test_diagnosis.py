import pytest

from agent.diagnosis import DiagnosisValidationError, validate_diagnosis_content


def test_validates_sample_diagnosis_shape():
    content = """
    {
      "problem_summary": "Elevated CPU utilization",
      "confidence": 0.8,
      "evidence": [{"metric": "CPUUtilization", "value": 92.1}],
      "hypotheses": [{"cause": "Traffic spike", "confidence": 0.8}],
      "recommended_steps": ["Review application logs"]
    }
    """
    result = validate_diagnosis_content(content)
    assert result.confidence == 0.8
    assert result.problem_summary == "Elevated CPU utilization"


def test_accepts_json_markdown_fence():
    content = """```json
    {"problem_summary":"Healthy","confidence":0.9,"evidence":[],"hypotheses":[],"recommended_steps":[]}
    ```"""
    assert validate_diagnosis_content(content).problem_summary == "Healthy"


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        '{"problem_summary":"Missing required fields"}',
        '{"problem_summary":"Bad confidence","confidence":1.5,"evidence":[],"hypotheses":[],"recommended_steps":[]}',
        '{"problem_summary":"Bad type","confidence":"high","evidence":[],"hypotheses":[],"recommended_steps":[]}',
    ],
)
def test_rejects_invalid_diagnosis(content):
    with pytest.raises(DiagnosisValidationError):
        validate_diagnosis_content(content)
