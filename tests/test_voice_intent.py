from echo_bot.voice_intent import extract_wake_prompt


def test_english_wake_word_and_punctuation():
    assert extract_wake_prompt("Hey Echo, what's the plan?") == "what's the plan?"


def test_echo_in_middle_of_sentence():
    assert extract_wake_prompt("yo Echo can you hear us") == "can you hear us"


def test_hinglish_request_keeps_original_words():
    assert extract_wake_prompt("Echo meri awaaj aa ri hai?") == "meri awaaj aa ri hai?"


def test_hindi_request_after_devanagari_echo():
    assert extract_wake_prompt("इको, मेरी आवाज़ आ रही है?") == "मेरी आवाज़ आ रही है?"


def test_hindi_echo_transcription_variants():
    for wake in ("इको", "एको", "ईको", "ऐको", "eko"):
        assert extract_wake_prompt(f"{wake} मेरी बात सुनो") == "मेरी बात सुनो"


def test_hindi_prefix_before_echo():
    assert extract_wake_prompt("अरे इको, क्या कर रहे हो?") == "क्या कर रहे हो?"


def test_echo_without_request_returns_empty_prompt():
    assert extract_wake_prompt("Echo!") == ""


def test_unaddressed_speech_does_not_wake_echo():
    assert extract_wake_prompt("we should play another round") is None


def test_echo_is_case_insensitive_and_not_part_of_other_words():
    assert extract_wake_prompt("ECHO tell me a joke") == "tell me a joke"
    assert extract_wake_prompt("the echoes are loud") is None
