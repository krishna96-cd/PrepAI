import { useEffect, useRef, useState } from 'react';

type SttEvent =
  | { type: 'partial'; text: string }
  | { type: 'final'; text: string }
  | { type: 'ready' }
  | { type: 'error'; error: string };

export function useStreamingSTT(wsUrl: string) {
  const [connected, setConnected] = useState(false);
  const [listening, setListening] = useState(false);
  const [partial, setPartial] = useState('');
  const [finals, setFinals] = useState<string[]>([]);

  const wsRef = useRef<WebSocket | null>(null);
  const mediaRecRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const pingRef = useRef<number | null>(null);

  const stopMedia = () => {
    mediaRecRef.current?.stop();
    mediaRecRef.current = null;
    streamRef.current?.getTracks().forEach(t => t.stop());
    streamRef.current = null;
    setListening(false);
  };

  const disconnect = () => {
    if (pingRef.current) { window.clearInterval(pingRef.current); pingRef.current = null; }
    wsRef.current?.close();
    wsRef.current = null;
    setConnected(false);
  };

  const start = async () => {
    // 1) mic
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
        channelCount: 1,
        sampleRate: 48000 // browser will adapt; 48k is fine for Opus
      }
    });
    streamRef.current = stream;

    // 2) ws
    const ws = new WebSocket(wsUrl);
    ws.binaryType = 'arraybuffer';

    ws.onopen = () => {
      setConnected(true);
      // heartbeat
      pingRef.current = window.setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: 'ping' }));
      }, 15000);
      // 3) start recorder once socket is up
      const rec = new MediaRecorder(stream, {
        mimeType: 'audio/webm;codecs=opus',
        audioBitsPerSecond: 128000
      });
      mediaRecRef.current = rec;
      rec.ondataavailable = async (e: BlobEvent) => {
        if (e.data && e.data.size > 0 && ws.readyState === WebSocket.OPEN) {
          const buf = await e.data.arrayBuffer();
          ws.send(buf); // binary frame
        }
      };
      rec.start(250); // 250ms chunks
      setListening(true);
    };

    ws.onmessage = (ev) => {
      try {
        const msg: SttEvent = JSON.parse(ev.data);
        if (msg.type === 'partial') setPartial(msg.text);
        else if (msg.type === 'final') {
          setFinals(f => [...f, msg.text]);
          setPartial('');
        }
      } catch {
        // ignore non-JSON (if any)
      }
    };

    ws.onerror = (e) => {
      console.error('WS error', e);
    };

    ws.onclose = () => {
      stopMedia();
      disconnect();
    };

    wsRef.current = ws;
  };

  const stop = () => {
    stopMedia();
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'close' }));
    }
    disconnect();
  };

  useEffect(() => () => stop(), []); // cleanup on unmount

  return {
    connected,
    listening,
    partial,
    finals,
    start,
    stop,
    resetFinals: () => setFinals([]),
  };
}
