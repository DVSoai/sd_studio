"""General preferences shared with the media workers."""
KEYS = frozenset("""
ai-gemini-web-profiles ai-chatgpt-web-profiles ai-online-order ai-local-order
models-directory voiceover-translation voiceover-context-first voiceover-online-source
voiceover-local-source voiceover-google-fallback voiceover-local-language voiceover-local-voice
voiceover-online-language voiceover-online-records-edge voiceover-online-records-capcut voiceover-capcut-catalog-url
voiceover-online-voice-capcut voiceover-online-voice-edge voiceover-online-voice-google voiceover-target-language
voiceover-context voiceover-glossary voiceover-translate-lyrics voiceover-api-batch-size
voiceover-cast voiceover-cast-presets voiceover-speed voiceover-gap-ms
voiceover-web-browsers voiceover-web-tabs voiceover-web-batch-size voiceover-engine
voiceover-local-engine voiceover-reference-enabled voiceover-reference voiceover-online-engine
comic-ai-mode comic-online-source comic-local-source comic-reading-order
comic-detection-size comic-inpainting-size comic-font-size comic-context-notes
review-online-engine review-online-language review-online-records-edge review-online-records-capcut
review-capcut-catalog-url review-online-voice-capcut review-online-voice-edge review-online-voice-google
review-local-language review-local-voice review-capcut-url review-capcut-private
review-mode review-voice-id review-context-profiles review-style review-tone
review-genre review-ai-mode review-ai-source review-context
review-rate review-gap-ms review-pause-ms review-density
review-voice-engine review-local-engine review-reference review-reference-enabled
tts-use-reference tts-clone-model tts-clone-language tts-clone-profile
tts-engine tts-local-model tts-online-provider tts-speed
tts-capcut-private tts-capcut-url voiceover-capcut-private voiceover-capcut-url
voice-name tts-voice-capcut tts-voice-capcut-web tts-voice-edge
tts-voice-google tts-catalog-edge tts-catalog-capcut tts-capcut-catalog-url
tts-chatter-language tts-voice-vieneu tts-voice-chatterbox tts-voice-piper
tts-voice-kokoro stt-language stt-model stt-line-width
subtitle-ai-mode download-quality catalog-cache-mb video-download
manga-download video-export-folder assistant-enabled assistant-auto
assistant-source
""".split())
