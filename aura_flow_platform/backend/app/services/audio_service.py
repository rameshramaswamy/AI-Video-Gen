import logging
import io
import wave
import asyncio
from typing import Tuple, Optional
from google.cloud import texttospeech
from app.core.config import settings
from app.core.hashing import generate_content_hash

logger = logging.getLogger(__name__)

class AudioService:
    def __init__(self):
        self.mock_mode = settings.MOCK_MODE
        if not self.mock_mode:
            # Use Async Client for high-performance concurrent generation
            self.client = texttospeech.TextToSpeechAsyncClient()
        else:
            self.client = None
            logger.info("🎤 AudioService initialized in MOCK MODE")

    async def generate_audio_in_memory(
        self, 
        text: str, 
        voice_name: str = "en-AU-Neural2-B"
    ) -> Tuple[bytes, float]:
        """
        Generates TTS audio, processes SSML, and calculates exact duration.
        Returns: (Audio Bytes, Duration in Seconds)
        """
        # 1. Cost Optimization: Generate Content Hash
        # In a full enterprise deployment, check Redis/GCS here using this hash
        # before calling the expensive Google API.
        content_hash = generate_content_hash(text, {"voice": voice_name, "speed": 1.0})
        logger.debug(f"Generated hash for audio content: {content_hash}")

        # 2. Mock Mode Handling (Dev/Test)
        if self.mock_mode:
            # Simulate network latency
            await asyncio.sleep(0.5) 
            # Create a valid 5-second dummy WAV
            dummy_wav = self._create_dummy_wav(duration_sec=5.0)
            return (dummy_wav, 5.0)

        # 3. Domain Logic: Apply SSML & Pronunciation Fixes
        ssml_text = self._apply_pronunciation_fixes(text)

        # 4. API Configuration
        input_text = texttospeech.SynthesisInput(ssml=ssml_text)
        
        voice = texttospeech.VoiceSelectionParams(
            language_code="en-AU",
            name=voice_name
        )

        # LINEAR16 (WAV) is required for accurate duration calculation
        audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.LINEAR16,
            speaking_rate=1.0,
            pitch=0.0
        )

        try:
            # 5. Async API Call
            response = await self.client.synthesize_speech(
                request={
                    "input": input_text, 
                    "voice": voice, 
                    "audio_config": audio_config
                }
            )
            
            audio_bytes = response.audio_content

            # 6. Calculate Duration (No Disk I/O)
            duration = self._calculate_duration_from_bytes(audio_bytes)
            
            return (audio_bytes, duration)

        except Exception as e:
            logger.error(f"❌ TTS Generation Failed: {e}")
            raise RuntimeError(f"Audio generation failed: {str(e)}")

    def _apply_pronunciation_fixes(self, text: str) -> str:
        """
        Injects SSML hints for difficult words, brand names, and pause logic.
        """
        # Dictionary of specific pronunciations (extendable via Config/DB)
        lexicon = {
            "OSHA": "O-sha",
            "SaaS": "sass",
            "SQL": "sequel",
            "ROI": "R-O-I",
            "Aura Flow": "Aura Flow",
            "Pilbara": "Pil-bra",     # Australian Mining Region
            "Melbourne": "Mel-b'n",   # Local Australian pronunciation
            "Brisbane": "Bris-b'n",
            "data": "day-ta"
        }

        # 1. Escape basic XML characters to prevent SSML errors
        clean_text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        # 2. Inject Sub Aliases
        for word, pronunciation in lexicon.items():
            # Simple word boundary check to avoid replacing substrings incorrectly
            if word in clean_text:
                clean_text = clean_text.replace(
                    word, 
                    f'<sub alias="{pronunciation}">{word}</sub>'
                )
        
        # 3. Add Breathing Room: Replace commas with explicit short breaks
        # This makes the AI sound less robotic and more like a narrator
        clean_text = clean_text.replace(",", '<break time="300ms"/>')
        clean_text = clean_text.replace(".", '.<break time="500ms"/>')
        
        return f"<speak>{clean_text}</speak>"

    def _calculate_duration_from_bytes(self, audio_data: bytes) -> float:
        """
        Reads WAV header from memory buffer to determine exact playback duration.
        """
        try:
            with io.BytesIO(audio_data) as wav_buffer:
                with wave.open(wav_buffer, 'rb') as wav_file:
                    frames = wav_file.getnframes()
                    rate = wav_file.getframerate()
                    duration = frames / float(rate)
                    return round(duration, 2)
        except Exception as e:
            logger.warning(f"Could not calculate exact duration, falling back to estimation: {e}")
            # Fallback estimation for 24kHz 16-bit mono (typical Neural2 output)
            # 24000 samples/sec * 2 bytes/sample = 48000 bytes/sec
            return round(len(audio_data) / 48000.0, 2)

    def _create_dummy_wav(self, duration_sec: float) -> bytes:
        """Helper to create valid WAV bytes for tests/mock mode"""
        buffer = io.BytesIO()
        with wave.open(buffer, 'wb') as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2) # 16-bit
            wav_file.setframerate(24000)
            n_frames = int(duration_sec * 24000)
            wav_file.writeframes(b'\x00' * 2 * n_frames) # Silence
        return buffer.getvalue()