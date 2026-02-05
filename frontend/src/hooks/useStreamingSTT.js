import { useEffect, useRef, useState } from 'react';

export function useStreamingSTT(wsUrl) {
  const [connected, setConnected] = useState(false);
  const [listening, setListening] = useState(false);
  const [partial, setPartial] = useState('');
  const [finals, setFinals] = useState([]);

  const wsRef = useRef(null);
  const audioContextRef = useRef(null);
  const sourceRef = useRef(null);
  const workletRef = useRef(null);
  const streamRef = useRef(null);
  const pingRef = useRef(null);
  const wantsReconnectRef = useRef(false);

  const stopMedia = async () => {
    try { workletRef.current?.port.close(); } catch {}
    try { sourceRef.current?.disconnect(); } catch {}
    try { await audioContextRef.current?.close(); } catch {}
    workletRef.current = null;
    sourceRef.current = null;
    audioContextRef.current = null;
    streamRef.current?.getTracks().forEach(t => t.stop());
    streamRef.current = null;
    setListening(false);
  };

  const disconnect = () => {
    if (pingRef.current) { window.clearInterval(pingRef.current); pingRef.current = null; }
    try { wsRef.current?.close(); } catch {}
    wsRef.current = null;
    setConnected(false);
  };

  const start = async () => {
    wantsReconnectRef.current = true;

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
        channelCount: 1
      }
    });
    streamRef.current = stream;

    const ac = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 48000 });
    audioContextRef.current = ac;
    await ac.audioWorklet.addModule('/pcm-worklet.js');

    const source = ac.createMediaStreamSource(stream);
    sourceRef.current = source;

    const worklet = new AudioWorkletNode(ac, 'pcm-worklet', { numberOfInputs: 1, numberOfOutputs: 0 });
    workletRef.current = worklet;

    const ws = new WebSocket(wsUrl);
    ws.binaryType = 'arraybuffer';

    ws.onopen = () => {
      setConnected(true);
      // keepalive
      pingRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: 'ping' }));
      }, 10000);

      // connect graph last so we don't push before ws is open
      source.connect(worklet);

      worklet.port.onmessage = (ev) => {
        const buf = ev.data; // ArrayBuffer (PCM16 @ 16kHz)
        if (ws.readyState !== WebSocket.OPEN) return;
        // simple backpressure guard
        if (ws.bufferedAmount > 2_000_000) return; // drop if >2MB queued
        ws.send(buf);
      };

      setListening(true);
    };

    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.type === 'partial') setPartial(msg.text || '');
        else if (msg.type === 'final') { setFinals(f => [...f, msg.text || '']); setPartial(''); }
      } catch (e) {
        // ignore non-JSON
      }
    };

    ws.onerror = () => { setConnected(false); };

    ws.onclose = (e) => {
      setConnected(false);
      wsRef.current = null;
      if (wantsReconnectRef.current && e.code !== 1000) {
        setTimeout(() => { if (wantsReconnectRef.current) start(); }, 1500);
      }
    };

    wsRef.current = ws;
  };

  const stop = () => {
    wantsReconnectRef.current = false;
    try { wsRef.current?.send(JSON.stringify({ type: 'close' })); } catch {}
    stopMedia();
    disconnect();
  };

  return { connected, listening, partial, finals, start, stop, resetFinals: () => setFinals([]) };
}