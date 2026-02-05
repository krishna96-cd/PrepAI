import asyncio
import json
import os
import base64
import io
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

# Audio processing constants
CHUNK_MS = 300                # MediaRecorder timeslice (client)
TARGET_WINDOW_MS = 3000       # batch ~3s of audio
MAX_BUFFER_BYTES = 4_000_000  # guardrail

class WebmAccumulator:
    def __init__(self):
        self.parts = []
        self.ms = 0
        self.last_processed_ms = 0

    def add(self, chunk: bytes):
        self.parts.append(chunk)
        self.ms += CHUNK_MS

    def ready(self) -> bool:
        return self.ms >= TARGET_WINDOW_MS

    def clear(self):
        # Keep some overlap for continuous processing
        overlap_ms = 1000  # Keep 1 second overlap
        overlap_chunks = overlap_ms // CHUNK_MS
        
        if len(self.parts) > overlap_chunks:
            # Keep the last few chunks for overlap
            self.parts = self.parts[-overlap_chunks:]
            self.ms = overlap_ms
        else:
            # If not enough chunks, keep everything
            pass

    def to_bytes(self) -> bytes:
        data = b"".join(self.parts)
        return data[:MAX_BUFFER_BYTES]

def webm_to_wav_bytes(webm_bytes: bytes) -> bytes:
    """Convert WebM/Opus to WAV using ffmpeg"""
    import subprocess
    p = subprocess.Popen(
        [
            "ffmpeg", "-loglevel", "quiet",
            "-f", "webm", "-i", "pipe:0",
            "-ac", "1", "-ar", "16000",
            "-f", "wav", "pipe:1",
        ],
        stdin=subprocess.PIPE, 
        stdout=subprocess.PIPE
    )
    wav_bytes, _ = p.communicate(webm_bytes)
    return wav_bytes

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

    async def whisper_processor():
        acc = WebmAccumulator()
        print("[DEBUG] Starting WebM + FFmpeg + Whisper processor...")
        try:
            while True:
                msg = await ws.receive()

                if isinstance(msg.get("bytes"), (bytes, bytearray)):
                    acc.add(msg["bytes"])
                    print(f"[DEBUG] Added chunk: {len(msg['bytes'])} bytes, total: {acc.ms}ms, chunks: {len(acc.parts)}")

                    if acc.ready():
                        webm_bytes = acc.to_bytes()
                        print(f"[DEBUG] Processing {len(webm_bytes)} bytes of WebM audio ({acc.ms}ms)")
                        acc.clear()

                        wav_bytes = webm_to_wav_bytes(webm_bytes)
                        if not wav_bytes:
                            print("[ERROR] Failed to convert WebM to WAV")
                            continue

                        buf = io.BytesIO(wav_bytes)
                        buf.name = "audio.wav"
                        buf.seek(0)

                        try:
                            res = client.audio.transcriptions.create(
                                model="whisper-1",
                                file=buf,
                                language="en",
                                response_format="json",
                            )
                            text = (res.text or "").strip()
                            if text:
                                print(f"[DEBUG] Whisper result: {text}")
                                await ws.send_text(json.dumps({"type": "final", "text": text}))
                            else:
                                print("[DEBUG] Whisper returned empty text")
                        except Exception as e:
                            print("[ERROR] Whisper:", e)

                elif "type" in msg and msg["type"] == "websocket.disconnect":
                    break
                else:
                    data = msg.get("text")
                    if data:
                        try:
                            obj = json.loads(data)
                            if obj.get("type") == "close":
                                break
                        except Exception:
                            pass
        except WebSocketDisconnect:
            pass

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
