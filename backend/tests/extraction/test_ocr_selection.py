from app.extraction.text import OcrCandidate, _candidate, _choose


def test_high_confidence_snippet_does_not_replace_a_complete_page():
    baseline = OcrCandidate("Complete baseline", 82, 100)
    corrected = OcrCandidate("Complete corrected", 89, 95)
    sparse = OcrCandidate("One word", 99, 20)
    assert _choose([baseline, corrected, sparse]) == corrected


def test_tsv_confidence_weights_words_and_keeps_line_evidence():
    sample = (
        "header\n"
        "5\t1\t1\t1\t1\t1\t0\t0\t0\t0\t90\tTotal:\n"
        "5\t1\t1\t1\t1\t2\t0\t0\t0\t0\t100\t8.00\n"
        "5\t1\t1\t1\t2\t1\t0\t0\t0\t0\t95\tDue\n"
    )
    result = _candidate(sample)
    assert result.text == "Total: 8.00\nDue"
    assert result.characters == 13
    assert 93 < result.confidence < 95
