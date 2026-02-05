import { useEffect, useRef, useState } from 'react';

export function useStreamingSTTMediaRecorder(wsUrl) {
  const [connected, setConnected] = useState(false);
  const [listening, setListening] = useState(false);
  const [partial, setPartial] = useState('');
  const [finals, setFinals] = useState([]);

  const wsRef = useRef(null);
  const audioContextRef = useRef(null);
  const processorRef = useRef(null);
  const streamRef = useRef(null);
  const pingRef = useRef(null);
  const wantsReconnectRef = useRef(false);

  const stopMedia = async () => {
    try { 
      processorRef.current?.disconnect();
      audioContextRef.current?.close();
    } catch {}
    processorRef.current = null;
    audioContextRef.current = null;
    streamRef.current?.getTracks().forEach(t => t.stop());
    streamRef.current = null;
    setListening(false);
  };

  const disconnect = () => {
    if (pingRef.current) { 
      window.clearInterval(pingRef.current); 
      pingRef.current = null; 
    }
    try { wsRef.current?.close(); } catch {}
    wsRef.current = null;
    setConnected(false);
  };

  const start = async () => {
    wantsReconnectRef.current = true;

    try {
      // Get user media with proper constraints for raw PCM
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: false, // AGC often hurts ASR; enable only if needed
          channelCount: 1,
          sampleRate: 16000 // Target 16kHz for Whisper
        }
      });
      streamRef.current = stream;

      // Create AudioContext for raw PCM processing
      const audioContext = new (window.AudioContext || window.webkitAudioContext)({
        sampleRate: 16000
      });
      audioContextRef.current = audioContext;

      // Create WebSocket connection
      const ws = new WebSocket(wsUrl);
      ws.binaryType = 'arraybuffer'; // For raw PCM data

      ws.onopen = () => {
        console.log('[STT] WebSocket connected');
        setConnected(true);
        
        // Keepalive ping
        pingRef.current = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: 'ping' }));
          }
        }, 10000);

        // Create ScriptProcessorNode for raw PCM capture
        const processor = audioContext.createScriptProcessor(4096, 1, 1);
        processorRef.current = processor;

        processor.onaudioprocess = (event) => {
          if (ws.readyState === WebSocket.OPEN) {
            const inputBuffer = event.inputBuffer;
            const inputData = inputBuffer.getChannelData(0);
            
            // Convert Float32Array to Int16Array PCM
            const pcmData = new Int16Array(inputData.length);
            for (let i = 0; i < inputData.length; i++) {
              // Convert from [-1, 1] to [-32768, 32767]
              pcmData[i] = Math.max(-32768, Math.min(32767, inputData[i] * 32768));
            }
            
            console.log(`[STT] Sending PCM chunk: ${pcmData.length * 2} bytes`);
            ws.send(pcmData.buffer); // Send raw PCM
          }
        };

        // Connect audio stream to processor
        const source = audioContext.createMediaStreamSource(stream);
        source.connect(processor);
        processor.connect(audioContext.destination);

        setListening(true);
        console.log('[STT] Started listening with raw PCM capture.');
      };

      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === 'partial') setPartial(msg.text || '');
          else if (msg.type === 'final') { 
            setFinals(f => [...f, msg.text || '']); 
            setPartial(''); 
          }
        } catch (e) {
          // ignore non-JSON
        }
      };

      ws.onerror = () => { 
        console.error('[STT] WebSocket error');
        setConnected(false); 
      };

      ws.onclose = (e) => {
        console.log('[STT] WebSocket closed:', e.code, e.reason);
        setConnected(false);
        wsRef.current = null;
        if (wantsReconnectRef.current && e.code !== 1000) {
          setTimeout(() => { 
            if (wantsReconnectRef.current) start(); 
          }, 1500);
        }
      };

      wsRef.current = ws;

    } catch (error) {
      console.error('[STT] Error starting audio stream:', error);
      setListening(false);
      // Optionally, show an error to the user
    }
  };

  const stop = () => {
    wantsReconnectRef.current = false;
    try { wsRef.current?.send(JSON.stringify({ type: 'close' })); } catch {}
    stopMedia();
    disconnect();
  };

  return { connected, listening, partial, finals, start, stop, resetFinals: () => setFinals([]) };
}
