import asyncio
import json
import os
import traceback
import numpy as np

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse
from fastapi.middleware.cors import CORSMiddleware

# Try to import Whisper, fallback to Vosk if not available
try:
    from faster_whisper import WhisperModel
    import webrtcvad
    WHISPER_AVAILABLE = True
    print("[INFO] Whisper and WebRTC VAD available")
except ImportError:
    WHISPER_AVAILABLE = False
    print("[WARNING] Whisper not available, falling back to Vosk")
    from vosk import Model, KaldiRecognizer

SAMPLE_RATE = 16000
MAX_CONNECTIONS = 10
active_connections = 0

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize models
whisper_model = None
vad = None
vosk_model = None

if WHISPER_AVAILABLE:
    try:
        print("[INFO] Loading Whisper model...")
        whisper_model = WhisperModel("small", device="cpu", compute_type="int8")
        vad = webrtcvad.Vad(2)  # 0..3 (3 = most aggressive)
        print("[INFO] Whisper model loaded successfully!")
    except Exception as e:
        print(f"[ERROR] Failed to load Whisper model: {e}")
        WHISPER_AVAILABLE = False

if not WHISPER_AVAILABLE:
    # Fallback to Vosk
    MODEL_PATH = os.environ.get("VOSK_MODEL", "./vosk-model-en-us-0.22")
    if os.path.exists(MODEL_PATH):
        try:
            print(f"[INFO] Loading Vosk model from {MODEL_PATH}...")
            vosk_model = Model(MODEL_PATH)
            print(f"[OK] Vosk model loaded successfully!")
        except Exception as e:
            print(f"[ERROR] Failed to load Vosk model: {e}")
            vosk_model = None
    else:
        print(f"[WARNING] Vosk model not found at {MODEL_PATH}")

def is_speech(pcm16, sample_rate=16000):
    """Check if audio contains speech using WebRTC VAD"""
    if not WHISPER_AVAILABLE or vad is None:
        return True  # Assume speech if VAD not available
    try:
        return vad.is_speech(pcm16, sample_rate)
    except:
        return True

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
                    
                transcript = f"Simulated transcript #{counter} at {asyncio.get_event_loop().time()}"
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

    if active_connections >= MAX_CONNECTIONS:
        await ws.close(code=1013, reason="Server overloaded")
        return

    await ws.accept()
    active_connections += 1
    print(f"[INFO] WebSocket accepted, starting connection handler ({active_connections}/{MAX_CONNECTIONS})")

    # Send initial connection message
    try:
        await ws.send_text(json.dumps({
            "type": "ready",
            "message": "WebSocket connected successfully"
        }))
    except WebSocketDisconnect:
        print("[INFO] WebSocket disconnected during ready message")
        return
    except Exception as e:
        print(f"[ERROR] Error sending ready message: {e}")
        return

    # Check if we have any model available
    if not WHISPER_AVAILABLE and vosk_model is None:
        print("[ERROR] No speech recognition model available, falling back to simulation")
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

    if WHISPER_AVAILABLE:
        print("[INFO] Using Whisper for speech recognition")
        await handle_whisper_stream(ws)
    else:
        print("[INFO] Using Vosk for speech recognition")
        await handle_vosk_stream(ws)

async def handle_whisper_stream(ws):
    """Handle audio stream with Whisper"""
    buf = bytearray()
    frame_ms = 20
    bytes_per_frame = int(16000 * 2 * (frame_ms/1000.0))  # PCM16 -> 2 bytes/sample
    
    partial_text = ""
    silence_frames = 0
    max_silence_frames = 15  # ~300ms of silence
    
    try:
        while True:
            if ws.client_state.name != "CONNECTED":
                print("[INFO] WebSocket not connected, stopping Whisper stream")
                break
                
            msg = await ws.receive()
            
            if isinstance(msg.get("bytes"), (bytes, bytearray)):
                print(f"[DEBUG] Received PCM data: {len(msg['bytes'])} bytes")
                buf.extend(msg["bytes"])
                
                # VAD-driven endpointing
                while len(buf) >= bytes_per_frame:
                    frame = bytes(buf[:bytes_per_frame])
                    del buf[:bytes_per_frame]
                    
                    # Check if frame contains speech
                    if is_speech(frame, 16000):
                        silence_frames = 0
                    else:
                        silence_frames += 1
                
                # Decode when we have enough data or detect silence
                if len(buf) >= 16000*2 or silence_frames >= max_silence_frames:  # ~1 sec or silence
                    if len(buf) >= 16000*2:
                        # Convert to float32 [-1,1]
                        pcm = np.frombuffer(bytes(buf[:16000*2]), dtype=np.int16).astype(np.float32) / 32768.0
                        del buf[:16000*2]
                        
                        try:
                            segments, _ = whisper_model.transcribe(
                                pcm, 
                                language="en", 
                                beam_size=5, 
                                vad_filter=True, 
                                vad_parameters=dict(min_silence_duration_ms=300)
                            )
                            out = "".join([seg.text for seg in segments]).strip()
                            
                            if out:
                                partial_text += (" " + out).strip()
                                print(f"[DEBUG] Sending partial result: {partial_text}")
                                
                                if ws.client_state.name == "CONNECTED":
                                    try:
                                        await ws.send_text(json.dumps({"type": "partial", "text": partial_text}))
                                    except WebSocketDisconnect:
                                        print("[INFO] WebSocket disconnected during partial result send")
                                        break
                                    except Exception as e:
                                        print(f"[ERROR] Error sending partial result: {e}")
                                        break
                                        
                                # If we detected silence, finalize the text
                                if silence_frames >= max_silence_frames:
                                    if partial_text.strip():
                                        print(f"[DEBUG] Sending final result: {partial_text}")
                                        if ws.client_state.name == "CONNECTED":
                                            try:
                                                await ws.send_text(json.dumps({"type": "final", "text": partial_text}))
                                            except WebSocketDisconnect:
                                                print("[INFO] WebSocket disconnected during final result send")
                                                break
                                            except Exception as e:
                                                print(f"[ERROR] Error sending final result: {e}")
                                                break
                                        partial_text = ""
                                    silence_frames = 0
                        except Exception as e:
                            print(f"[ERROR] Whisper processing error: {e}")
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
        print("[INFO] WebSocket disconnected during Whisper stream")
    except Exception as e:
        print(f"[ERROR] Whisper stream error: {e}")
        print(f"[ERROR] Error type: {type(e)}")
        import traceback
        print(f"[ERROR] Traceback: {traceback.format_exc()}")

async def handle_vosk_stream(ws):
    """Handle audio stream with Vosk (fallback)"""
    rec = KaldiRecognizer(vosk_model, SAMPLE_RATE)
    rec.SetWords(True)
    print("[DEBUG] KaldiRecognizer created successfully")

    try:
        while True:
            if ws.client_state.name != "CONNECTED":
                print("[INFO] WebSocket not connected, stopping Vosk stream")
                break
                
            msg = await ws.receive()
            if isinstance(msg.get("bytes"), (bytes, bytearray)):
                print(f"[DEBUG] Received PCM data: {len(msg['bytes'])} bytes")
                
                try:
                    if rec.AcceptWaveform(msg["bytes"]):
                        print("[DEBUG] Vosk accepted waveform")
                        res = json.loads(rec.Result())
                        txt = res.get("text", "").strip()
                        if txt:
                            print(f"[DEBUG] Sending final result: {txt}")
                            if ws.client_state.name == "CONNECTED":
                                try:
                                    await ws.send_text(json.dumps({"type": "final", "text": txt}))
                                except WebSocketDisconnect:
                                    print("[INFO] WebSocket disconnected during final result send")
                                    break
                                except Exception as e:
                                    print(f"[ERROR] Error sending final result: {e}")
                                    break
                    else:
                        part = json.loads(rec.PartialResult()).get("partial", "").strip()
                        if part:
                            print(f"[DEBUG] Sending partial result: {part}")
                            if ws.client_state.name == "CONNECTED":
                                try:
                                    await ws.send_text(json.dumps({"type": "partial", "text": part}))
                                except WebSocketDisconnect:
                                    print("[INFO] WebSocket disconnected during partial result send")
                                    break
                                except Exception as e:
                                    print(f"[ERROR] Error sending partial result: {e}")
                                    break
                except Exception as e:
                    print(f"[ERROR] Vosk processing error: {e}")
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
        print("[INFO] WebSocket disconnected during Vosk stream")
    except Exception as e:
        print(f"[ERROR] Vosk stream error: {e}")

@app.get("/health")
def health():
    return PlainTextResponse("ok")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)
