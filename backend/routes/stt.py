import asyncio
import json
import os
import pdb
import tempfile
from typing import AsyncIterator

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse
from vosk import Model, KaldiRecognizer

import subprocess

MODEL_PATH = os.environ.get("VOSK_MODEL", "./vosk-model-en-us-0.22")
SAMPLE_RATE = 16000  # Vosk prefers 8k/16k mono

from fastapi import APIRouter

router = APIRouter()

# Initialize Vosk model only if it exists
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

async def webm_opus_to_pcm_stream(proc: subprocess.Popen) -> AsyncIterator[bytes]:
  """
  Reads PCM16 mono 16k from ffmpeg stdout in small chunks.
  """
  loop = asyncio.get_event_loop()
  while True:
    chunk = await loop.run_in_executor(None, proc.stdout.read, 3200)  # 100ms @16kHz * 2 bytes = 3200
    if not chunk:
      break
    yield chunk

def spawn_ffmpeg():
  # We feed webm/opus binary frames to stdin, transcode to raw s16le mono 16k
  return subprocess.Popen(
    [
      "ffmpeg",
      "-loglevel", "quiet",
      "-fflags", "+genpts",
      "-i", "pipe:0",
      "-ac", "1",
      "-ar", str(SAMPLE_RATE),
      "-f", "s16le",
      "pipe:1",
    ],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    bufsize=0,
    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
  )

@router.websocket("/stt")
async def stt_socket(ws: WebSocket):
  await ws.accept()
  print("[INFO] WebSocket accepted, starting connection handler")
  
  # Send initial connection message
  await ws.send_text(json.dumps({
    "type": "ready",
    "message": "WebSocket connected successfully"
  }))
  
  if vosk_model is None:
    # Simulation mode - send fake transcripts
    print("[SIMULATION] Running in simulation mode (no Vosk model)")
    try:
      while True:
        try:
          msg = await ws.receive()
          if "type" in msg and msg["type"] == "websocket.disconnect":
            break
        except Exception as e:
          print(f"[ERROR] Error receiving message: {e}")
          break
        
        # Send simulated transcript every 3 seconds
        await asyncio.sleep(3)
        try:
          await ws.send_text(json.dumps({
            "type": "final", 
            "text": f"Simulated transcript at {asyncio.get_event_loop().time()}"
          }))
        except Exception as e:
          print(f"[ERROR] Error sending message: {e}")
          break
    except WebSocketDisconnect:
      print("[INFO] WebSocket disconnected in simulation mode")
    return

  # Check if ffmpeg is available
  try:
    subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
    print("at stt.py")
    print("[INFO] ffmpeg found, using real STT")
  except (subprocess.CalledProcessError, FileNotFoundError):
    print("[WARNING] ffmpeg not found - falling back to simulation mode")
    # Start simulation loop
    simulation_task = asyncio.create_task(simulation_loop(ws))
    try:
      pdb.set_trace()
      await simulation_task
    except asyncio.CancelledError:
      print("[INFO] Simulation task was cancelled")
    except WebSocketDisconnect:
      print("[INFO] WebSocket disconnected during simulation", WebSocketDisconnect)
    except Exception as e:
      print(f"[ERROR] WebSocket error: {e}")
    finally:
      try:
        simulation_task.cancel()
      except:
        pass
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

  # Use real STT with ffmpeg + Vosk
  ff = spawn_ffmpeg()
  rec = KaldiRecognizer(vosk_model, SAMPLE_RATE)
  rec.SetWords(True)

  async def recognizer_task():
    async for pcm in webm_opus_to_pcm_stream(ff):
      if rec.AcceptWaveform(pcm):
        res = json.loads(rec.Result())
        txt = res.get("text", "").strip()
        if txt:
          await ws.send_text(json.dumps({"type": "final", "text": txt}))
      else:
        part = json.loads(rec.PartialResult()).get("partial", "").strip()
        if part:
          await ws.send_text(json.dumps({"type": "partial", "text": part}))
    res = json.loads(rec.FinalResult())
    txt = res.get("text", "").strip()
    if txt:
      await ws.send_text(json.dumps({"type": "final", "text": txt}))

  recog_task = asyncio.create_task(recognizer_task())

  try:
    while True:
      try:
        msg = await ws.receive()
        if "type" in msg and msg["type"] == "websocket.disconnect":
          break
        if isinstance(msg.get("bytes"), (bytes, bytearray)):
          try:
            ff.stdin.write(msg["bytes"])
            ff.stdin.flush()
          except Exception as e:
            print(f"[ERROR] Error writing to ffmpeg: {e}")
            break
          continue
        data = msg.get("text")
        if data:

          try:
            obj = json.loads(data)
            if obj.get("type") == "ping":
              await ws.send_text(json.dumps({"type": "pong"}))
            elif obj.get("type") == "close":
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
    print("[INFO] WebSocket disconnected normally")
  except Exception as e:
    print(f"[ERROR] WebSocket error: {e}")
  finally:
    try: ff.stdin.close()
    except Exception: pass
    try: await recog_task
    except Exception: pass
    ff.terminate()
    try: ff.wait(timeout=1)
    except Exception: ff.kill()
    try: await ws.close()
    except (RuntimeError, Exception) as e:
      print(f"[INFO] WebSocket cleanup: {e}")
      pass

async def simulation_loop(ws):
  """Send simulated transcripts every 3 seconds"""
  counter = 0
  try:
    while True:
      await asyncio.sleep(3)
      counter += 1
      try:
        transcript = f"Simulated transcript #{counter} at {asyncio.get_event_loop().time()}"
        print(f"[SIMULATION] Sending: {transcript}")
        await ws.send_text(json.dumps({
          "type": "final", 
          "text": transcript
        }))
        print(f"[SIMULATION] Successfully sent transcript #{counter}")
      except WebSocketDisconnect:
        print("[INFO] WebSocket disconnected during simulation")
        break
      except Exception as e:
        print(f"[ERROR] Error sending simulation: {e}")
        break
  except asyncio.CancelledError:
    print("[INFO] Simulation loop cancelled")
    raise  # Re-raise to properly handle cancellation
  
  ff = spawn_ffmpeg()
  rec = KaldiRecognizer(vosk_model, SAMPLE_RATE)
  rec.SetWords(True)

  # Writer task: consume ffmpeg stdout -> Vosk -> send partial/final
  async def recognizer_task():
    async for pcm in webm_opus_to_pcm_stream(ff):
      if rec.AcceptWaveform(pcm):
        res = json.loads(rec.Result())
        txt = res.get("text", "").strip()
        if txt:
          await ws.send_text(json.dumps({"type": "final", "text": txt}))
      else:
        # partial result
        part = json.loads(rec.PartialResult()).get("partial", "").strip()
        if part:
          await ws.send_text(json.dumps({"type": "partial", "text": part}))
    # flush last
    res = json.loads(rec.FinalResult())
    txt = res.get("text", "").strip()
    if txt:
      await ws.send_text(json.dumps({"type": "final", "text": txt}))

  recog_task = asyncio.create_task(recognizer_task())

  try:
    while True:
      msg = await ws.receive()
      if "type" in msg and msg["type"] == "websocket.disconnect":
        break

      # Binary audio chunk
      if isinstance(msg.get("bytes"), (bytes, bytearray)):
        ff.stdin.write(msg["bytes"])
        continue

      # JSON control frames
      data = msg.get("text")
      if data:
        try:
          obj = json.loads(data)
          if obj.get("type") == "ping":
            await ws.send_text(json.dumps({"type": "pong"}))
          elif obj.get("type") == "close":
            break
        except Exception:
          pass

  except WebSocketDisconnect:
    print("[INFO] WebSocket disconnected normally")
  except Exception as e:
    print(f"[ERROR] WebSocket error: {e}")
  finally:
    try:
      ff.stdin.close()
    except Exception:
      pass
    try:
      await recog_task
    except Exception:
      pass
    ff.terminate()
    try:
      ff.wait(timeout=1)
    except Exception:
      ff.kill()

    try:

      await ws.close()
    except (RuntimeError, Exception) as e:
      # WebSocket already closed or other error
      print(f"[INFO] WebSocket cleanup: {e}")
      pass

@router.get("/health")
def health():
  return PlainTextResponse("ok")

# Remove the uvicorn runner since we're using main.py
