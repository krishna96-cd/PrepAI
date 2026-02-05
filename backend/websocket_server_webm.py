import asyncio
import json
import os
import subprocess
import tempfile
import io
from typing import AsyncIterator

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse
import openai
from openai import AsyncOpenAI

# OpenAI Configuration (use .env, never commit real keys)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
aclient = AsyncOpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

MAX_CONNECTIONS = 10
conn_sem = asyncio.Semaphore(MAX_CONNECTIONS)

# Audio processing constants
CHUNK_MS = 300                # client timeslice
TARGET_WINDOW_MS = 3000       # ~3s per request
MAX_BUFFER_BYTES = 4_000_000  # guard rail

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

class WebmAccumulator:
    def __init__(self):
        self.parts = []
        self.ms = 0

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

async def webm_to_wav_bytes_async(webm_bytes: bytes) -> bytes:
    """Convert WebM/Opus to WAV using async ffmpeg with robust error handling"""
    # Validate input
    if not webm_bytes or len(webm_bytes) < 100:
        raise RuntimeError(f"Invalid WebM data: {len(webm_bytes)} bytes")
    
    # Check for WebM header
    if not (webm_bytes.startswith(b'\x1a\x45\xdf\xa3') or webm_bytes.startswith(b'RIFF')):
        print(f"[WARNING] Invalid WebM header: {webm_bytes[:20].hex()}")
        # Try to continue anyway - some browsers might have different headers
    
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-loglevel", "error",
        "-i", "pipe:0",          # let ffmpeg auto-detect; safer across browsers
        "-ac", "1", "-ar", "16000",
        "-f", "wav", "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    out, err = await proc.communicate(webm_bytes)
    if proc.returncode != 0 or not out:
        error_msg = err.decode(errors='ignore')[:200] if err else "Unknown error"
        print(f"[FFMPEG ERROR] Input size: {len(webm_bytes)} bytes")
        print(f"[FFMPEG ERROR] Header: {webm_bytes[:20].hex()}")
        raise RuntimeError(f"ffmpeg failed: {error_msg}")
    return out

async def raw_pcm_to_wav_bytes(pcm_bytes: bytes) -> bytes:
    """Convert raw PCM to WAV format"""
    import wave
    import io
    
    # Raw PCM from frontend: 16-bit signed integers at 16kHz mono
    sample_rate = 16000
    channels = 1
    sample_width = 2  # 16-bit
    
    # Validate PCM data length (must be even for 16-bit samples)
    if len(pcm_bytes) % 2 != 0:
        print(f"[WARNING] Odd PCM length: {len(pcm_bytes)} bytes, padding")
        pcm_bytes += b'\x00'  # Pad with zero
    
    wav_buffer = io.BytesIO()
    with wave.open(wav_buffer, 'wb') as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(sample_width)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm_bytes)
    
    wav_buffer.seek(0)
    return wav_buffer.getvalue()

async def transcribe_wav(wav_bytes: bytes) -> str:
    """Transcribe WAV audio using async OpenAI Whisper"""
    buf = io.BytesIO(wav_bytes)
    buf.name = "audio.wav"
    buf.seek(0)
    res = await aclient.audio.transcriptions.create(
        model="whisper-1",
        file=buf,
        language="en",
    )
    return (res.text or "").strip()

async def ping_loop(ws):
    """Send keepalive pings every 20 seconds"""
    try:
        while True:
            await asyncio.sleep(20)
            try:
                if ws.client_state.name == "CONNECTED":
                    await ws.send_text(json.dumps({"type": "ping"}))
                    print("[PING] Sent keepalive ping")
                else:
                    print("[PING] WebSocket not connected, stopping ping loop")
                    break
            except WebSocketDisconnect:
                print("[PING] WebSocket disconnected, stopping ping loop")
                break
            except Exception as e:
                print(f"[PING] Error sending ping: {e}")
                break
    except asyncio.CancelledError:
        print("[PING] Ping loop cancelled")
        raise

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
                    
                transcript = f"Simulated transcript #{counter} - WebM + FFmpeg + Whisper would process this"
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
    # Origin validation
    allowed_origins = {"http://localhost:3000", "https://yourapp.com", "http://127.0.0.1:3000"}
    origin = ws.headers.get("origin")
    if origin not in allowed_origins:
        await ws.close(code=1008, reason="Origin not allowed")
        return
    
    # Connection limiting with semaphore
    if not conn_sem.locked() and conn_sem._value <= 0:
        await ws.close(code=1013, reason="Server overloaded")
        return
    
    await conn_sem.acquire()
    try:
        await ws.accept()
        print(f"[INFO] WebSocket accepted, starting WebM + FFmpeg + Whisper handler ({MAX_CONNECTIONS - conn_sem._value}/{MAX_CONNECTIONS})")

        # Send ready message
        try:
            await ws.send_text(json.dumps({
                "type": "ready",
                "message": "WebM + FFmpeg + Whisper WebSocket connected successfully",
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
            ping_task = asyncio.create_task(ping_loop(ws))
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
                    ping_task.cancel()
                except:
                    pass
            return
        else:
            print(f"[INFO] OpenAI API configured, using WebM + FFmpeg + Whisper for STT")

        async def whisper_processor():
            acc = WebmAccumulator()
            last_text = ""  # For overlap deduplication
            print("[DEBUG] Starting async WebM + FFmpeg + Whisper processor...")
            try:
                while True:
                    msg = await ws.receive()

                    if isinstance(msg.get("bytes"), (bytes, bytearray)):
                        chunk_bytes = msg["bytes"]
                        print(f"[DEBUG] Added chunk: {len(chunk_bytes)} bytes, total: {acc.ms}ms, chunks: {len(acc.parts)}")
                        print(f"[DEBUG] Chunk header: {chunk_bytes[:20].hex()}")
                        print(f"[DEBUG] Chunk type: {type(chunk_bytes)}")
                        print(f"[DEBUG] First 50 bytes: {chunk_bytes[:50].hex()}")
                        
                        # Check if this looks like WebM
                        if chunk_bytes.startswith(b'\x1a\x45\xdf\xa3'):
                            print("[DEBUG] ✓ Valid WebM header detected")
                        elif chunk_bytes.startswith(b'RIFF'):
                            print("[DEBUG] ✓ WAV header detected")
                        else:
                            print("[DEBUG] ⚠ Unknown format - might be raw PCM or corrupted")
                        
                        acc.add(chunk_bytes)

                        if acc.ready():
                            webm_bytes = acc.to_bytes()
                            chunk_count = len(acc.parts)
                            print(f"[DEBUG] Processing {len(webm_bytes)} bytes of WebM audio ({acc.ms}ms)")
                            print(f"[DEBUG] Combined header: {webm_bytes[:20].hex()}")
                            print(f"[DEBUG] Chunk count: {chunk_count}")
                            acc.clear()

                            # Process raw PCM chunks (no minimum required)
                            if chunk_count >= 1:  # Process any PCM chunks
                                try:
                                    print("[DEBUG] Processing as raw PCM")
                                    wav_bytes = await raw_pcm_to_wav_bytes(webm_bytes)
                                    
                                    text = await transcribe_wav(wav_bytes)
                                    if text and text != last_text:  # Skip duplicates
                                        print(f"[DEBUG] Whisper result: {text}")
                                        await ws.send_text(json.dumps({"type": "final", "text": text}))
                                        last_text = text
                                    elif text == last_text:
                                        print(f"[DEBUG] Skipping duplicate: {text}")
                                    else:
                                        print("[DEBUG] Whisper returned empty text")
                                except Exception as e:
                                    print("[ERROR] Async processing:", e)
                            else:
                                print(f"[DEBUG] No chunks to process")

                    elif "type" in msg and msg["type"] == "websocket.disconnect":
                        break
                    else:
                        data = msg.get("text")
                        if data:
                            try:
                                obj = json.loads(data)
                                if obj.get("type") == "close":
                                    break
                                elif obj.get("type") == "po ng":
                                    print("[PONG] Received pong response")
                            except Exception:
                                pass
            except WebSocketDisconnect:
                pass

        # Start the Whisper processor and ping loop
        processor_task = asyncio.create_task(whisper_processor())
        ping_task = asyncio.create_task(ping_loop(ws))

        try:
            await processor_task
        except WebSocketDisconnect:
            print("[INFO] WebSocket disconnected normally")
        except Exception as e:
            print(f"[ERROR] WebSocket error: {e}")
        finally:
            print(f"[INFO] Connection closed ({MAX_CONNECTIONS - conn_sem._value}/{MAX_CONNECTIONS})")
            try: 
                processor_task.cancel()
                ping_task.cancel()
            except Exception: 
                pass
    finally:
        conn_sem.release()

@app.get("/health")
def health():
    return PlainTextResponse("ok")

async def check_ffmpeg():
    """Check if ffmpeg is available on PATH"""
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-version",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        await proc.wait()
        return proc.returncode == 0
    except FileNotFoundError:
        return False

if __name__ == "__main__":
    print("[INFO] Starting async WebM + FFmpeg + Whisper WebSocket STT server...")
    print(f"[INFO] OpenAI API Key: {'Configured' if OPENAI_API_KEY and OPENAI_API_KEY != 'sk-your-openai-key-here' else 'Not configured'}")
    print(f"[INFO] Max connections: {MAX_CONNECTIONS}")
    print(f"[INFO] Target window: {TARGET_WINDOW_MS}ms ({TARGET_WINDOW_MS/1000}s)")
    
    # Check FFmpeg availability
    import asyncio
    ffmpeg_available = asyncio.run(check_ffmpeg())
    if not ffmpeg_available:
        print("[ERROR] FFmpeg not found on PATH. Please install FFmpeg and ensure it's accessible.")
        print("[ERROR] Server will fall back to simulation mode.")
    else:
        print("[INFO] FFmpeg is available and ready")
    
    uvicorn.run(app, host="0.0.0.0", port=8001)
