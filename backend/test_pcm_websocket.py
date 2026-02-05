import asyncio
import websockets
import json
import time

async def test_pcm_websocket():
    uri = "ws://localhost:8001/stt"
    try:
        async with websockets.connect(uri) as websocket:
            print("✅ WebSocket connected successfully!")

            # Send a ping message
            await websocket.send(json.dumps({"type": "ping"}))
            print("✅ Ping sent")

            # Receive a pong response
            response = await websocket.recv()
            print(f"✅ Response received: {response}")

            # Send some dummy PCM data (16-bit PCM, 16000 Hz, mono)
            # This simulates what the frontend would send
            dummy_pcm = b'\x00\x01' * 1000  # 2000 bytes of dummy PCM data
            print(f"✅ Sending dummy PCM data: {len(dummy_pcm)} bytes")
            await websocket.send(dummy_pcm)

            # Wait for any responses
            try:
                while True:
                    response = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                    print(f"✅ Received: {response}")
            except asyncio.TimeoutError:
                print("⏰ No response received within 5 seconds")

            # Send a close message
            await websocket.send(json.dumps({"type": "close"}))
            print("✅ Close message sent")

    except Exception as e:
        print(f"❌ WebSocket connection failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_pcm_websocket())
