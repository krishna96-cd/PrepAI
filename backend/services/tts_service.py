import os
import base64
from openai import OpenAI
from typing import Optional

class TTSService:
    def __init__(self):
        self.client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY", "sk-your-openai-key-here"))
        self.model = "gpt-4o-mini-tts"  # Latest OpenAI TTS model
    
    async def text_to_speech(self, text: str, voice: str = "alloy") -> Optional[str]:
        """
        Convert text to speech using OpenAI's TTS model
        
        Args:
            text: Text to convert to speech
            voice: Voice to use (alloy, echo, fable, onyx, nova, shimmer)
            
        Returns:
            Base64 encoded audio data or None if error
        """
        try:
            response = self.client.audio.speech.create(
                model=self.model,
                voice=voice,
                input=text,
                response_format="mp3"
            )
            
            # Convert to base64 for transmission
            audio_data = response.content
            audio_base64 = base64.b64encode(audio_data).decode('utf-8')
            
            return audio_base64
            
        except Exception as e:
            print(f"[TTS] Error generating speech: {e}")
            return None
    
    async def generate_interview_response_audio(self, text: str, voice: str = "alloy") -> Optional[str]:
        """
        Generate audio for interview responses with optimized settings
        
        Args:
            text: Interview response text
            voice: Voice to use (alloy for professional, nova for friendly)
            
        Returns:
            Base64 encoded audio data
        """
        try:
            # Optimize text for speech (add pauses, emphasis)
            optimized_text = self._optimize_for_speech(text)
            
            response = self.client.audio.speech.create(
                model=self.model,
                voice=voice,
                input=optimized_text,
                response_format="mp3",
                speed=0.9  # Slightly slower for interview clarity
            )
            
            audio_data = response.content
            audio_base64 = base64.b64encode(audio_data).decode('utf-8')
            
            return audio_base64
            
        except Exception as e:
            print(f"[TTS] Error generating interview audio: {e}")
            return None
    
    def _optimize_for_speech(self, text: str) -> str:
        """
        Optimize text for better speech synthesis
        
        Args:
            text: Original text
            
        Returns:
            Optimized text for TTS
        """
        # Add pauses after sentences
        text = text.replace('.', '. ')
        text = text.replace('?', '? ')
        text = text.replace('!', '! ')
        
        # Add emphasis for important words
        text = text.replace('important', '**important**')
        text = text.replace('key', '**key**')
        text = text.replace('critical', '**critical**')
        
        # Add pauses for lists
        text = text.replace(',', ', ')
        
        return text

# Global TTS service instance
tts_service = TTSService()
