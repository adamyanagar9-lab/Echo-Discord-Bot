from echo_bot.voice_intent import extract_wake_prompt


def test_echo_wake_word_with_following_request():
    assert extract_wake_prompt("Hey Echo, what's the plan?") == "what's the plan?"


def test_echo_wake_word_in_middle_of_sentence():
    assert extract_wake_prompt("yo Echo can you hear us") == "can you hear us"


def test_echo_without_request_returns_empty_prompt():
    assert extract_wake_prompt("Echo!") == ""


def test_unaddressed_speech_does_not_wake_echo():
    assert extract_wake_prompt("we should play another round") is None


def test_wake_word_is_case_insensitive():
    assert extract_wake_prompt("ECHO tell me a joke") == "tell me a joke"
