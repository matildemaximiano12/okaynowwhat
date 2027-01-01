"""Model names and settings. To change a model or a temperature, edit this file only."""

CHAT_MODEL = "gemini-3.8-flash"      # the agent the student talks to
GRADES_MODEL = "gemini-3.8-flash"    # reading transcripts and running the quizzes
SEARCH_MODEL = "gemini-3.8-flash"    # the web search for study resources
BACKUP_MODELS = ("gemini-3.6-flash", "gemini-3.5-flash-lite")  # asked in this order when the model above does not answer
REST_SECONDS = 300                   # a model that was too slow is skipped for this long, then tried again
BUSY_SECONDS = 30                    # the same for a model that said at once that it is busy
GIVE_UP_SECONDS = 25                 # after this long without an answer, the models are not asked a second time
THINKING_LEVEL = "low"               # low, medium or high: lower answers faster (3.8 Flash cannot switch thinking off)

CHAT_TEMPERATURE = 0.4
MAX_ROUNDS = 6                       # most model calls for one student message
MODEL_RETRIES = 2                    # tries per model call on a temporary server error (500 or 503)
RETRY_WAIT = (2, 5, 10)              # seconds to wait before a retry
CHAT_TIMEOUT_MS = 12_000             # a chat or quiz call that takes longer is stopped 
SLOW_TIMEOUT_MS = 60_000             # the same for reading a file and for the web search, which really take longer

# One temperature per kind of model call outside the chat.
TEMPERATURES = {
    "grades_extraction": 0.1,        # reading numbers: as exact as possible
    "adaptive_career_question": 0.8,
    "career_discovery_report": 0.6,
    "degree_quiz_candidates": 0.2,
    "degree_quiz_question": 0.6,
    "degree_quiz_eliminate": 0.2,
    "degree_quiz_final": 0.3,
}
