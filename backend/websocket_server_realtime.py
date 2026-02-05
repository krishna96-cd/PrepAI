import asyncio
import json
import os
import base64
from typing import AsyncIterator

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse
import openai
from openai import OpenAI

# OpenAI Configuration (use .env, never commit real keys)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

MAX_CONNECTIONS = 10
active_connections = 0

# Create FastAPI app for WebSocket only
app = FastAPI()

# Add CORS middleware
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class RealtimeProcessor:
    def __init__(self):
        self.audio_buffer = b""
        self.buffer_size = 1024 * 16  # 16KB buffer
        self.min_chunks = 8  # Process after 8 chunks minimum
        self.chunk_count = 0
    
    def add_audio(self, audio_data: bytes):
        """Add audio data to buffer"""
        self.audio_buffer += audio_data
        self.chunk_count += 1
    
    def is_ready(self) -> bool:
        """Check if buffer is ready for processing"""
        return len(self.audio_buffer) >= self.buffer_size or self.chunk_count >= self.min_chunks
    
    def process_audio(self) -> str:
        """Process audio buffer using OpenAI Whisper API"""
        try:
            # Check minimum duration (0.1 seconds = 1600 samples at 16kHz)
            min_samples = 1600  # 0.1 seconds at 16kHz
            if len(self.audio_buffer) < min_samples * 2:  # 2 bytes per sample (16-bit)
                print(f"[DEBUG] Audio too short: {len(self.audio_buffer)} bytes, need at least {min_samples * 2}")
                return ""
            
            # Convert raw PCM to WAV format
            import io
            import wave
            
            # Create WAV file in memory
            wav_buffer = io.BytesIO()
            
            # Write WAV header and PCM data
            with wave.open(wav_buffer, 'wb') as wav_file:
                wav_file.setnchannels(1)  # Mono
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(16000)  # 16kHz sample rate
                wav_file.writeframes(self.audio_buffer)
            
            # Reset buffer position
            wav_buffer.seek(0)
            wav_buffer.name = "audio.wav"
            
            # Call OpenAI Whisper API
            response = client.audio.transcriptions.create(
                model="whisper-1",
                file=wav_buffer,
                response_format="json",
                language="en"
            )
            
            return response.text.strip()
        except Exception as e:
            print(f"[ERROR] Whisper API error: {e}")
            return ""
        finally:
            # Clear buffer after processing
            self.audio_buffer = b""
            self.chunk_count = 0

async def simulation_loop(ws):
    """Send simulated transcripts every 3 seconds"""
    counter = 0
    try:
        while True:
            await asyncio.sleep(3)
            counter += 1
            try:
                if ws.client_state.name != "CONNECTED":
                    print("[INFO] WebSocket not connected, stopping simulation")
                    break
                    
                transcript = f"Simulated transcript #{counter} - OpenAI Whisper would process this"
                print(f"[SIMULATION] Sending: {transcript}")
                
                if ws.client_state.name == "CONNECTED":
                    await ws.send_text(json.dumps({
                        "type": "final", 
                        "text": transcript
                    }))
                    print(f"[SIMULATION] Successfully sent transcript #{counter}")
                else:
                    print("[INFO] WebSocket not connected, skipping simulation")
                    break
            except WebSocketDisconnect:
                print("[INFO] WebSocket disconnected during simulation")
                break
            except Exception as e:
                print(f"[ERROR] Error sending simulation: {e}")
                break
    except asyncio.CancelledError:
        print("[INFO] Simulation loop cancelled")
        raise

@app.websocket("/stt")
async def stt_socket(ws: WebSocket):
    global active_connections
    
    # Check connection limit
    if active_connections >= MAX_CONNECTIONS:
        await ws.close(code=1013, reason="Server overloaded")
        return
        
    await ws.accept()
    active_connections += 1
    print(f"[INFO] WebSocket accepted, starting OpenAI STT handler ({active_connections}/{MAX_CONNECTIONS})")

    # Send ready message
    try:
        await ws.send_text(json.dumps({
            "type": "ready",
            "message": "OpenAI WebSocket connected successfully",
            "model": "whisper-1"
        }))
    except WebSocketDisconnect:
        print("[INFO] WebSocket disconnected during ready message")
        return
    except Exception as e:
        print(f"[ERROR] Error sending ready message: {e}")
        return

    # Check if OpenAI API key is available
    if not OPENAI_API_KEY or OPENAI_API_KEY == "sk-your-openai-key-here":
        print("[ERROR] OpenAI API key not configured, falling back to simulation")
        simulation_task = asyncio.create_task(simulation_loop(ws))
        try:
            await simulation_task
        except asyncio.CancelledError:
            print("[INFO] Simulation task was cancelled")
        except WebSocketDisconnect:
            print("[INFO] WebSocket disconnected during simulation")
        except Exception as e:
            print(f"[ERROR] WebSocket error: {e}")
        finally:
            try:
                simulation_task.cancel()
            except:
                pass
        return
    else:
        print(f"[INFO] OpenAI API configured, using Whisper for STT")

    # Create audio processor instance
    audio_processor = RealtimeProcessor()

    async def whisper_processor():
        print("[DEBUG] Starting OpenAI Whisper processor...")
        try:
            while True:
                # Guard: Check if WebSocket is still connected
                if ws.client_state.name != "CONNECTED":
                    print("[INFO] WebSocket not connected, stopping processor")
                    break
                    
                try:
                    msg = await ws.receive()
                    
                    if isinstance(msg.get("bytes"), (bytes, bytearray)):
                        audio_data = msg["bytes"]
                        print(f"[DEBUG] Received audio data: {len(audio_data)} bytes")
                        
                        # Add audio data to processor
                        audio_processor.add_audio(audio_data)
                        
                        print(f"[DEBUG] Buffer: {len(audio_processor.audio_buffer)} bytes, Chunks: {audio_processor.chunk_count}")
                        
                        # Process when buffer is ready
                        if audio_processor.is_ready():
                            print(f"[DEBUG] Processing audio - Buffer size: {len(audio_processor.audio_buffer)}, Chunks: {audio_processor.chunk_count}")
                            try:
                                text = audio_processor.process_audio()
                                if text:
                                    print(f"[DEBUG] Whisper result: {text}")
                                    
                                    # Send final result
                                    if ws.client_state.name == "CONNECTED":
                                        try:
                                            await ws.send_text(json.dumps({
                                                "type": "final", 
                                                "text": text
                                            }))
                                        except WebSocketDisconnect:
                                            print("[INFO] WebSocket disconnected during result send")
                                            break
                                        except Exception as e:
                                            print(f"[ERROR] Error sending result: {e}")
                                            break
                                
                            except Exception as e:
                                print(f"[ERROR] Audio processing error: {e}")
                                continue
                    
                    elif "type" in msg and msg["type"] == "websocket.disconnect":
                        print("[DEBUG] WebSocket disconnect message received")
                        break
                    else:
                        # Handle text messages (ping/pong, close)
                        data = msg.get("text")
                        if data:
                            try:
                                obj = json.loads(data)
                                if obj.get("type") == "ping":
                                    print("[DEBUG] Sending pong response")
                                    if ws.client_state.name == "CONNECTED":
                                        try:
                                            await ws.send_text(json.dumps({"type": "pong"}))
                                        except WebSocketDisconnect:
                                            print("[INFO] WebSocket disconnected during pong send")
                                            break
                                        except Exception as e:
                                            print(f"[ERROR] Error sending pong: {e}")
                                            break
                                elif obj.get("type") == "close":
                                    print("[DEBUG] Close message received - stopping session")
                                    break
                            except Exception as e:
                                print(f"[ERROR] Error handling text message: {e}")
                                pass
                except WebSocketDisconnect:
                    print("[INFO] WebSocket disconnected during receive")
                    break
                except Exception as e:
                    print(f"[ERROR] Error receiving message: {e}")
                    break
        except WebSocketDisconnect:
            print("[INFO] WebSocket disconnected during processor")
        except Exception as e:
            print(f"[ERROR] Whisper processor error: {e}")
            import traceback
            print(f"[ERROR] Traceback: {traceback.format_exc()}")

    # Start the Whisper processor
    processor_task = asyncio.create_task(whisper_processor())

    try:
        await processor_task
    except WebSocketDisconnect:
        print("[INFO] WebSocket disconnected normally")
    except Exception as e:
        print(f"[ERROR] WebSocket error: {e}")
    finally:
        active_connections = max(0, active_connections - 1)
        print(f"[INFO] Connection closed ({active_connections}/{MAX_CONNECTIONS})")

        try: 
            processor_task.cancel()
        except Exception: 
            pass

@app.get("/health")
def health():
    return PlainTextResponse("ok")

if __name__ == "__main__":
    print("[INFO] Starting OpenAI WebSocket STT server...")
    print(f"[INFO] OpenAI API Key: {'Configured' if OPENAI_API_KEY and OPENAI_API_KEY != 'sk-your-openai-key-here' else 'Not configured'}")
    print(f"[INFO] Max connections: {MAX_CONNECTIONS}")
    
    uvicorn.run(app, host="0.0.0.0", port=8001)
