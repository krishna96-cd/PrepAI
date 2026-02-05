#!/usr/bin/env python3
"""
Test WebSocket connection directly
"""
import asyncio
import websockets
import json

async def test_websocket():
    uri = "ws://localhost:8001/stt"
    try:
        async with websockets.connect(uri) as websocket:
            print("✅ WebSocket connected successfully!")
            
            # Send a ping message
            await websocket.send(json.dumps({"type": "ping"}))
            print("✅ Ping sent")
            
            # Wait for response
            response = await websocket.recv()
            print(f"✅ Response received: {response}")
            
            # Send close message
            await websocket.send(json.dumps({"type": "close"}))
            print("✅ Close message sent")
            
    except Exception as e:
        print(f"❌ WebSocket connection failed: {e}")

if __name__ == "__main__":
    print("Testing WebSocket connection to ws://localhost:8001/stt")
    asyncio.run(test_websocket())
