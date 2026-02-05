import { useEffect, useRef, useState } from 'react';

export function useStreamingSTTOpenAI(wsUrl) {
  const [connected, setConnected] = useState(false);
  const [listening, setListening] = useState(false);
  const [partial, setPartial] = useState('');
  const [finals, setFinals] = useState([]);

  const wsRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const streamRef = useRef(null);
  const pingRef = useRef(null);
  const wantsReconnectRef = useRef(false);

  const stopMedia = async () => {
    try {
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
        mediaRecorderRef.current.stop();
      }
    } catch (error) {
      console.error('[STT] Error stopping MediaRecorder:', error);
    }
    
    try {
      streamRef.current?.getTracks().forEach(track => track.stop());
    } catch (error) {
      console.error('[STT] Error stopping stream tracks:', error);
    }
    
    mediaRecorderRef.current = null;
    streamRef.current = null;
    setListening(false);
  };

  const disconnect = () => {
    if (pingRef.current) {
      window.clearInterval(pingRef.current);
      pingRef.current = null;
    }
    try {
      wsRef.current?.close();
    } catch (error) {
      console.error('[STT] Error closing WebSocket:', error);
    }
    wsRef.current = null;
    setConnected(false);
  };

  const start = async () => {
    wantsReconnectRef.current = true;

    try {
      // Get user media with optimized settings for OpenAI Whisper
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,           // Mono
          echoCancellation: true,     // Remove echo
          noiseSuppression: true,    // Reduce background noise
          autoGainControl: false,    // Disable AGC for consistency
          sampleRate: 16000,         // 16kHz for Whisper
          sampleSize: 16             // 16-bit samples
        }
      });
      
      streamRef.current = stream;
      console.log('[STT] Audio stream acquired for OpenAI Whisper');

      // Create MediaRecorder with WebM format (better for Whisper)
      const mediaRecorder = new MediaRecorder(stream, {
        mimeType: 'audio/webm;codecs=opus',
        audioBitsPerSecond: 128000  // 128kbps for high quality
      });
      
      mediaRecorderRef.current = mediaRecorder;

      // Handle data available - send larger chunks for better Whisper accuracy
      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0 && wsRef.current?.readyState === WebSocket.OPEN) {
          console.log(`[STT] Sending audio chunk to OpenAI: ${event.data.size} bytes`);
          wsRef.current.send(event.data);
        }
      };

      // Handle recording state changes
      mediaRecorder.onstart = () => {
        console.log('[STT] MediaRecorder started for OpenAI Whisper');
        setListening(true);
      };

      mediaRecorder.onstop = () => {
        console.log('[STT] MediaRecorder stopped');
        setListening(false);
      };

      mediaRecorder.onerror = (error) => {
        console.error('[STT] MediaRecorder error:', error);
        setListening(false);
      };

      // Start recording with larger chunks for better Whisper processing
      mediaRecorder.start(2000); // 2-second chunks for better accuracy
      console.log('[STT] MediaRecorder started with 2s chunks for OpenAI Whisper');

    } catch (error) {
      console.error('[STT] Error starting audio capture:', error);
      throw error;
    }
  };

  const stop = async () => {
    wantsReconnectRef.current = false;
    await stopMedia();
    disconnect();
  };

  const resetFinals = () => {
    setFinals([]);
    setPartial('');
  };

  const connect = () => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log('[STT] OpenAI WebSocket connected');
      setConnected(true);
      
      // Start ping/pong to keep connection alive
      pingRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: 'ping' }));
        }
      }, 30000); // Ping every 30 seconds
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        
        if (data.type === 'ready') {
          console.log('[STT] OpenAI server ready:', data.message);
          console.log('[STT] Using model:', data.model);
        } else if (data.type === 'partial') {
          setPartial(data.text);
        } else if (data.type === 'final') {
          setFinals(prev => [...prev, data.text]);
          setPartial('');
        }
      } catch (error) {
        console.error('[STT] Error parsing message:', error);
      }
    };

    ws.onclose = (event) => {
      console.log('[STT] OpenAI WebSocket closed:', event.code, event.reason);
      setConnected(false);
      setListening(false);
      
      if (pingRef.current) {
        window.clearInterval(pingRef.current);
        pingRef.current = null;
      }
      
      // Auto-reconnect if wanted
      if (wantsReconnectRef.current) {
        console.log('[STT] Attempting to reconnect to OpenAI in 2 seconds...');
        setTimeout(() => {
          if (wantsReconnectRef.current) {
            connect();
          }
        }, 2000);
      }
    };

    ws.onerror = (error) => {
      console.error('[STT] OpenAI WebSocket error:', error);
    };
  };

  useEffect(() => {
    connect();
    return () => {
      wantsReconnectRef.current = false;
      stop();
    };
  }, [wsUrl]);

  return {
    connected,
    listening,
    partial,
    finals,
    start,
    stop,
    resetFinals
  };
}
