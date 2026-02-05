class PCMWorklet extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this.sampleRate = 16000;
    this.buffer = [];
    this.bufferSize = 1024; // ~21ms at 48kHz
  }

  process(inputs, outputs, parameters) {
    const input = inputs[0];
    if (input.length > 0) {
      const inputData = input[0]; // mono
      
      // Accumulate samples
      for (let i = 0; i < inputData.length; i++) {
        this.buffer.push(inputData[i]);
      }
      
      // When we have enough samples, resample and send
      if (this.buffer.length >= this.bufferSize) {
        const resampled = this.resample(this.buffer, 48000, this.sampleRate);
        const pcm16 = this.floatToPCM16(resampled);
        
        this.port.postMessage(pcm16);
        this.buffer = [];
      }
    }
    
    return true; // Keep processor alive
  }
  
  resample(input, inputRate, outputRate) {
    const ratio = inputRate / outputRate;
    const outputLength = Math.floor(input.length / ratio);
    const output = new Float32Array(outputLength);
    
    for (let i = 0; i < outputLength; i++) {
      const index = Math.floor(i * ratio);
      output[i] = input[index];
    }
    
    return output;
  }
  
  floatToPCM16(input) {
    const buffer = new ArrayBuffer(input.length * 2);
    const view = new DataView(buffer);
    
    for (let i = 0; i < input.length; i++) {
      const sample = Math.max(-1, Math.min(1, input[i]));
      view.setInt16(i * 2, sample < 0 ? sample * 0x8000 : sample * 0x7FFF, true);
    }
    
    return buffer;
  }
}

registerProcessor('pcm-worklet', PCMWorklet);
