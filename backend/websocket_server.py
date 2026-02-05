import asyncio
import json
import os
import subprocess
from typing import AsyncIterator

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse
from vosk import Model, KaldiRecognizer
MODEL_PATH = os.environ.get("VOSK_MODEL", "./vosk-model-en-us-0.22")
SAMPLE_RATE = 16000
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

# Load Vosk model only once at startup
vosk_model = None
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
    print("[INFO] Please download the model:")
    print("   wget https://alphacephei.com/vosk/models/vosk-model-en-us-0.22.zip")
    print("   unzip vosk-model-en-us-0.22.zip")

# Removed ffmpeg functions - now using direct PCM input

async def simulation_loop(ws):
  """Send simulated transcripts every 3 seconds"""
  counter = 0
  try:
    while True:
      await asyncio.sleep(3)
      counter += 1
      try:
        # Check if WebSocket is still open before sending
        if ws.client_state.name != "CONNECTED":
          print("[INFO] WebSocket not connected, stopping simulation")
          break
          
        transcript = f"Simulated transcript #{counter} at {asyncio.get_event_loop().time()}"
        print(f"[SIMULATION] Sending: {transcript}")
        # Guard: Double-check connection before sending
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
    raise  # Re-raise to properly handle cancellation

@app.websocket("/stt")
async def stt_socket(ws: WebSocket):
  global active_connections
  
  # Check connection limit
  if active_connections >= MAX_CONNECTIONS:
    await ws.close(code=1013, reason="Server overloaded")
    return
    
  await ws.accept()
  active_connections += 1
  print(f"[INFO] WebSocket accepted, starting connection handler ({active_connections}/{MAX_CONNECTIONS})")

  # Send initial connection message
  # Send ready message with connection guard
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

  # Check if Vosk model is loaded
  if vosk_model is None:
    print("[ERROR] Vosk model not loaded, falling back to simulation")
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
    print(f"[INFO] Vosk model loaded successfully, using real STT")

  # Use real STT with direct PCM input (no ffmpeg needed!)
  print("[DEBUG] Creating KaldiRecognizer for direct PCM input...")
  rec = KaldiRecognizer(vosk_model, SAMPLE_RATE)
  rec.SetWords(True)
  print("[DEBUG] KaldiRecognizer created successfully")

  async def recognizer_task():
    print("[DEBUG] Starting recognizer task...")
    try:
      while True:
        # Guard: Check if WebSocket is still connected before processing
        if ws.client_state.name != "CONNECTED":
          print("[INFO] WebSocket not connected, stopping recognizer task")
          break
          
        # Wait for audio data
        try:
          msg = await ws.receive()
          if isinstance(msg.get("bytes"), (bytes, bytearray)):
            print(f"[DEBUG] Received PCM data: {len(msg['bytes'])} bytes")
            
            # Process PCM data directly with Vosk
            try:
              if rec.AcceptWaveform(msg["bytes"]):
                print("[DEBUG] Vosk accepted waveform")
                res = json.loads(rec.Result())
                txt = res.get("text", "").strip()
                if txt:
                  print(f"[DEBUG] Sending final result: {txt}")
                  # Guard: Check connection before sending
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
                    print("[INFO] WebSocket not connected, skipping final result")
                    break
              else:
                part = json.loads(rec.PartialResult()).get("partial", "").strip()
                if part:
                  print(f"[DEBUG] Sending partial result: {part}")
                  # Guard: Check connection before sending
                  if ws.client_state.name == "CONNECTED":
                    try:
                      await ws.send_text(json.dumps({"type": "partial", "text": part}))
                    except WebSocketDisconnect:
                      print("[INFO] WebSocket disconnected during partial result send")
                      break
                    except Exception as e:
                      print(f"[ERROR] Error sending partial result: {e}")
                      break
                  else:
                    print("[INFO] WebSocket not connected, skipping partial result")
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
                  # Guard: Check connection before sending pong
                  if ws.client_state.name == "CONNECTED":
                    try:
                      await ws.send_text(json.dumps({"type": "pong"}))
                    except WebSocketDisconnect:
                      print("[INFO] WebSocket disconnected during pong send")
                      break
                    except Exception as e:
                      print(f"[ERROR] Error sending pong: {e}")
                      break
                  else:
                    print("[INFO] WebSocket not connected, skipping pong")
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
      print("[INFO] WebSocket disconnected during recognizer task")
    except Exception as e:
      print(f"[ERROR] Recognizer task error: {e}")
      print(f"[ERROR] Error type: {type(e)}")
      import traceback
      print(f"[ERROR] Traceback: {traceback.format_exc()}")
      raise

  recog_task = asyncio.create_task(recognizer_task())

  try:
    await recog_task
  except WebSocketDisconnect:
    print("[INFO] WebSocket disconnected normally")
  except Exception as e:
    print(f"[ERROR] WebSocket error: {e}")
  finally:
    active_connections = max(0, active_connections - 1)
    print(f"[INFO] Connection closed ({active_connections}/{MAX_CONNECTIONS})")

    try: 
      recog_task.cancel()
    except Exception: 
      pass

@app.get("/health")
def health():
  return PlainTextResponse("ok")

if __name__ == "__main__":
    # For development, use HTTP (ws://)
    # For production with HTTPS, you'll need SSL certificates
    uvicorn.run(app, host="0.0.0.0", port=8001)
    
    # For HTTPS/WSS support, uncomment and configure:
    # uvicorn.run(
    #     app, 
    #     host="0.0.0.0", 
    #     port=8001,
    #     ssl_keyfile="path/to/key.pem",
    #     ssl_certfile="path/to/cert.pem"
    # )
