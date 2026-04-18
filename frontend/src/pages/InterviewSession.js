import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { assistantAPI, interviewAPI } from '../services/api';
import { useStreamingSTTMediaRecorder } from '../hooks/useStreamingSTTMediaRecorder';
import { 
  Mic, 
  MicOff, 
  Play, 
  Pause, 
  Square, 
  Settings, 
  Monitor, 
  Clock,
  Bot,
  Zap,
  Send,
  X,
  ChevronLeft
} from 'lucide-react';
import ChatMessage from '../components/ChatMessage';

const InterviewSession = () => {
  const { assistantId } = useParams();
  const navigate = useNavigate();
  const [assistant, setAssistant] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionActive, setSessionActive] = useState(false);
  const [microphoneAccess, setMicrophoneAccess] = useState(false);
  const [screenShare, setScreenShare] = useState(false);
  const [sessionTime, setSessionTime] = useState(0);
  const [sessionLimit, setSessionLimit] = useState(60); // minutes
  const [transcription, setTranscription] = useState([]);
  const [aiResponse, setAiResponse] = useState('');
  const [question, setQuestion] = useState('');
  const [currentSession, setCurrentSession] = useState(null);
  const [showTrainingConfirmation, setShowTrainingConfirmation] = useState(false);
  const [trainingDetails, setTrainingDetails] = useState(null);
  const [chatMessages, setChatMessages] = useState([]);
  const [isGeneratingResponse, setIsGeneratingResponse] = useState(false);
  const [conversationState, setConversationState] = useState({
    turn: 0,
    topics: [],
    lastQuestion: '',
    lastResponse: '',
    conversationFlow: 'initial'
  });

  // === Streaming STT Hook ===
  // Use wss:// for HTTPS frontend, ws:// for HTTP
  const WS_URL = window.location.protocol === 'https:' 
    ? `wss://localhost:8001/stt` 
    : `ws://localhost:8001/stt`;
  
  // Debug: Log the protocol being used
  console.log('Frontend protocol:', window.location.protocol);
  console.log('WebSocket URL:', WS_URL);
  const {
    connected,
    listening,
    partial,
    finals,
    start: startSTT,
    stop: stopSTT,
    resetFinals
  } = useStreamingSTTMediaRecorder(WS_URL);

  // === Session timers ===
  const timerRef = useRef(null);

  // Map streaming STT results to transcription state
  useEffect(() => {
    console.log('[DEBUG] Transcription update - finals:', finals, 'partial:', partial);
    const items = [
      ...finals.map((t, i) => ({
        id: i + 1,
        text: t,
        isFinal: true,
        speaker: 'interviewee',
        timestamp: new Date().toISOString()
      }))
    ];
    if (partial) {
      items.push({
        id: 999999,
        text: partial,
        isFinal: false,
        speaker: 'interviewee',
        timestamp: new Date().toISOString()
      });
    }
    console.log('[DEBUG] Setting transcription items:', items);
    setTranscription(items);
  }, [finals, partial]);

  // Debug microphone access
  useEffect(() => {
    console.log('[DEBUG] Microphone status changed - connected:', connected, 'listening:', listening);
  }, [connected, listening]);

  useEffect(() => {
    fetchAssistant();
    requestMicrophoneAccess();

    // Global Enter-to-send, but ignore if focused on input/textarea/contentEditable
    const handleKeyPress = (event) => {
      const target = event.target;
      const isTyping =
        target?.tagName === 'INPUT' ||
        target?.tagName === 'TEXTAREA' ||
        target?.isContentEditable;
      if (isTyping) return;

      if (event.key === 'Enter' && sessionActive && transcription.length > 0) {
        event.preventDefault();
        event.stopPropagation();
        handleEnterKey();
      }
    };

    document.addEventListener('keydown', handleKeyPress);

    return () => {
      document.removeEventListener('keydown', handleKeyPress);
      // Cleanup timers
      if (timerRef.current) clearInterval(timerRef.current);
      // Don't stop STT automatically - let user control it
    };
  }, [assistantId, sessionActive, transcription.length]);

  const fetchAssistant = async () => {
    try {
      const response = await assistantAPI.getById(assistantId);
      if (response.ok) {
        setAssistant(response.data);
      } else {
        console.error('Failed to fetch assistant');
        navigate('/');
      }
    } catch (error) {
      console.error('Error fetching assistant:', error);
      navigate('/');
    } finally {
      setLoading(false);
    }
  };

  const requestMicrophoneAccess = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: false, // AGC often hurts ASR; enable only if needed
          channelCount: 1
        }
      });
      setMicrophoneAccess(true);
      // Stop the test stream after getting permission
      stream.getTracks().forEach(track => track.stop());
    } catch (error) {
      console.error('Microphone access denied or unavailable:', error);
      setMicrophoneAccess(false);
    }
  };

  // MediaRecorder handles continuous recording - no need for restart logic

  const startSession = async () => {
    try {
      console.log('[DEBUG] Starting session...');
      setSessionActive(true);
      setSessionTime(0);

      // Clear any previous transcription and reset STT
      setTranscription([]);
      setAiResponse('');
      resetFinals();

      console.log('[DEBUG] Starting STT...');
      // Start streaming STT (mic + WebSocket)
      await startSTT();
      console.log('[DEBUG] STT started, connected:', connected, 'listening:', listening);

      // Create interview session and train the model
      const sessionResponse = await interviewAPI.createSession(
        parseInt(assistantId),
        `Interview with ${assistant?.name || 'Assistant'}`
      );

      if (sessionResponse.ok) {
        setCurrentSession(sessionResponse.data);
        
        // Show training confirmation with assistant details
        setTrainingDetails({
          assistant: assistant,
          trainedPrompt: sessionResponse.data.trained_prompt,
          sessionName: sessionResponse.data.session_name
        });
        setShowTrainingConfirmation(true);
        
        // Display initial AI greeting
        setAiResponse("Hello! I'm ready to conduct your interview. I've been trained with your resume data and the assistant's expertise. Please start speaking when you're ready.");

        // Start timer
        timerRef.current = setInterval(() => {
          setSessionTime(prev => prev + 1);
        }, 1000);
      } else {
        console.error('Failed to create session:', sessionResponse.data);
        alert('Failed to start session. Please try again.');
      }
    } catch (error) {
      console.error('Error starting session:', error);
      alert('Error starting session. Please try again.');
    }
  };

  // WebSocket connection is handled by useStreamingSTT hook

  const stopSession = () => {
    setSessionActive(false);

    if (timerRef.current) clearInterval(timerRef.current);

    // Stop streaming STT and cleanup
    stopSTT();
    
    // Clear transcription and reset STT finals
    setTranscription([]);
    setAiResponse('');
    resetFinals(); // Reset the streaming STT finals array
    
    // Clear chat history
    setChatMessages([]);
    setIsGeneratingResponse(false);
    
    // Reset conversation state
    setConversationState({
      turn: 0,
      topics: [],
      lastQuestion: '',
      lastResponse: '',
      conversationFlow: 'initial'
    });
    
    // Clear current session and close any modals
    setCurrentSession(null);
    setShowTrainingConfirmation(false);
    setTrainingDetails(null);
  };

  // Streaming STT handles all audio processing automatically

  // Helper function to extract topic from text
  const extractTopicFromText = (text) => {
    const textLower = text.toLowerCase();
    const topics = {
      "experience": ["experience", "worked", "job", "career", "background"],
      "skills": ["skills", "programming", "coding", "technology", "programming language"],
      "projects": ["project", "built", "developed", "created", "implemented"],
      "education": ["education", "degree", "university", "college", "studied"],
      "challenges": ["challenge", "difficult", "problem", "issue", "struggle"],
      "goals": ["goal", "want", "aspire", "future", "plan"],
      "teamwork": ["team", "collaborate", "work with", "group", "together"]
    };
    
    for (const [topic, keywords] of Object.entries(topics)) {
      if (keywords.some(keyword => textLower.includes(keyword))) {
        return topic;
      }
    }
    return "general";
  };

  const generateAIResponse = async (question) => {
    if (!currentSession) {
      console.log('[DEBUG] No current session for AI response');
      return;
    }

    setIsGeneratingResponse(true);
    
    // Add user message to chat
    const userMessage = {
      id: Date.now(),
      message: question,
      isUser: true,
      timestamp: new Date().toISOString()
    };
    setChatMessages(prev => [...prev, userMessage]);

    try {
      console.log('[DEBUG] Generating AI response for:', question);
      console.log('[DEBUG] Full conversation history:', chatMessages);
      
      // Send the question with full conversation context
      // The backend will handle conversation analysis and memory
      const response = await interviewAPI.generateAIResponse(
        currentSession.id,
        question,
        [] // Empty context array - backend will build full context
      );

      console.log('[DEBUG] AI response result:', response);

      if (response.ok) {
        console.log('[DEBUG] AI response received:', response.data.response);
        
        // Add AI response to chat
        const aiMessage = {
          id: Date.now() + 1,
          message: response.data.response,
          isUser: false,
          timestamp: new Date().toISOString()
        };
        setChatMessages(prev => [...prev, aiMessage]);
        
        // Update conversation state
        setConversationState(prev => ({
          turn: prev.turn + 1,
          topics: [...prev.topics, extractTopicFromText(question)],
          lastQuestion: question,
          lastResponse: response.data.response,
          conversationFlow: prev.turn === 0 ? 'initial' : 'follow_up'
        }));
        
        // Also update the old aiResponse for backward compatibility
        setAiResponse(response.data.response);
        
        // Show conversation flow indicator
        console.log('✅ AI response added with conversational memory');
        console.log('📊 Conversation state:', {
          turn: conversationState.turn + 1,
          topics: [...conversationState.topics, extractTopicFromText(question)],
          flow: conversationState.turn === 0 ? 'initial' : 'follow_up'
        });
      } else {
        console.error('Failed to generate AI response:', response.data);
        const errorMessage = {
          id: Date.now() + 1,
          message: 'Sorry, I encountered an error generating a response. Please try again.',
          isUser: false,
          timestamp: new Date().toISOString()
        };
        setChatMessages(prev => [...prev, errorMessage]);
        alert('Failed to generate AI response: ' + (response.data?.detail || 'Unknown error'));
      }
    } catch (error) {
      console.error('Error generating AI response:', error);
      const errorMessage = {
        id: Date.now() + 1,
        message: 'Sorry, I encountered an error. Please try again.',
        isUser: false,
        timestamp: new Date().toISOString()
      };
      setChatMessages(prev => [...prev, errorMessage]);
      alert('Error generating AI response: ' + error.message);
    } finally {
      setIsGeneratingResponse(false);
    }
  };

  const handleEnterKey = async () => {
    console.log('[DEBUG] Enter key pressed!');
    console.log('[DEBUG] Current session:', currentSession);
    console.log('[DEBUG] Transcription length:', transcription.length);
    console.log('[DEBUG] Transcription items:', transcription);

    if (!currentSession) {
      console.log('[DEBUG] No current session, cannot process transcript');
      alert('No active session. Please start a session first.');
      return;
    }

    if (transcription.length === 0) {
      console.log('[DEBUG] No transcription available');
      alert('No transcription to send. Please speak first.');
      return;
    }

    // Send only final transcription when Enter is pressed
    const fullTranscript = transcription.filter(t => t.isFinal).map(t => t.text).join(' ');

    console.log('[DEBUG] All transcription items:', transcription);
    console.log('[DEBUG] Full transcript to send:', fullTranscript);

    if (fullTranscript.trim()) {
      console.log('[DEBUG] Processing transcript:', fullTranscript);
      try {
        const timestamp = new Date().toISOString();
        const speaker = 'interviewee';

        // Process transcription with trained model
        console.log('[DEBUG] Sending to processTranscription...');
        const processResponse = await interviewAPI.processTranscription(
          currentSession.id,
          fullTranscript,
          speaker,
          timestamp
        );
        
        if (!processResponse.ok) {
          console.error('[ERROR] Process transcription failed:', processResponse.data);
          alert('Failed to process transcription. Please try again.');
          return;
        }
        console.log('[DEBUG] Process transcription successful');

        // Generate AI response using the trained model
        console.log('[DEBUG] Generating AI response...');
        await generateAIResponse(fullTranscript);

        // Clear the transcription after sending and reset STT
        console.log('[DEBUG] Clearing transcription and resetting STT...');
        setTranscription([]);
        resetFinals(); // Reset the streaming STT hook to start fresh
        
        // Show brief success message
        console.log('✅ Transcript sent and cleared. Ready for new conversation.');
      } catch (error) {
        console.error('Error processing transcript:', error);
        alert('Error processing transcript: ' + error.message);
      }
    } else {
      console.log('[DEBUG] No final transcript to send');
      alert('No final transcription available. Please wait for speech recognition to complete.');
    }
  };

  // MediaRecorder handles continuous recording - no restart needed

  const handleManualQuestion = () => {
    if (question.trim()) {
      generateAIResponse(question);
      setQuestion('');
    }
  };

  const clearChatHistory = () => {
    setChatMessages([]);
    setAiResponse('');
  };

  const formatTime = (seconds) => {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = seconds % 60;
    return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  if (!assistant) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <h2 className="text-xl font-semibold text-gray-900 mb-2">Assistant not found</h2>
          <button
            onClick={() => navigate('/')}
            className="btn-primary"
          >
            Back to Dashboard
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-4">
            <button
              onClick={() => navigate('/')}
              className="flex items-center text-gray-600 hover:text-gray-900"
            >
              <ChevronLeft className="h-5 w-5 mr-1" />
              Back to Dashboard
            </button>
            <div className="h-6 w-px bg-gray-300"></div>
            <h1 className="text-xl font-semibold text-gray-900">{assistant.name}</h1>
          </div>

          <div className="flex items-center space-x-4">
            <div className="flex items-center text-sm text-gray-600">
              <Clock className="h-4 w-4 mr-1" />
              {formatTime(sessionTime)} / {sessionLimit}m
            </div>

            {sessionActive ? (
              <button
                onClick={stopSession}
                className="btn-danger flex items-center space-x-2"
              >
                <Square className="h-4 w-4" />
                <span>End Session</span>
              </button>
            ) : (
              <button
                onClick={startSession}
                disabled={!microphoneAccess}
                className="btn-primary flex items-center space-x-2 disabled:opacity-50"
              >
                <Play className="h-4 w-4" />
                <span>Start Session</span>
              </button>
            )}
          </div>
        </div>
      </div>

      {sessionActive && !connected && (
        <div className="mx-6 mt-3 rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
          <strong>Speech-to-text is not connected.</strong> The interview page uses a separate WebSocket server on port <strong>8001</strong>. With your backend venv activated, open another terminal and run:
          <code className="mt-2 block rounded border border-amber-200 bg-white p-2 font-mono text-xs">
            {`cd backend && python websocket_server_pcm.py`}
          </code>
          Keep that process running while you use the interview. The main API (<code className="rounded bg-amber-100 px-1">python main.py</code> on port 8000) does not start this service.
        </div>
      )}

      {/* Main Content */}
      <div className="flex h-[calc(100vh-80px)]">
        {/* Left Panel - Live Transcription */}
        <div className="flex-1 bg-white border-r border-gray-200 p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">
              Live Transcription
              {transcription.length > 0 && (
                <span className="ml-2 px-2 py-1 bg-green-100 text-green-800 text-xs rounded-full">
                  {transcription.length} items - Press Enter to send
                </span>
              )}
            </h2>
            <div className="flex items-center space-x-4">
              {!connected ? (
                <div className="flex items-center text-gray-400">
                  <MicOff className="h-4 w-4 mr-1" />
                  <span className="text-sm">Disconnected</span>
                </div>
              ) : listening ? (
                <div className="flex items-center text-green-600">
                  <Mic className="h-4 w-4 mr-1" />
                  <span className="text-sm">Listening...</span>
                </div>
              ) : (
                <div className="flex items-center text-orange-600">
                  <Mic className="h-4 w-4 mr-1 animate-pulse" />
                  <span className="text-sm">Connecting...</span>
                </div>
              )}
              {sessionActive && (
                <div className="text-xs text-gray-500">
                  Monitoring: {listening ? 'Active' : 'Inactive'}
                </div>
              )}
              {sessionActive && (
                <div className="flex items-center space-x-2">
                  {transcription.length > 0 && (
                    <>
                      <span className="text-sm text-blue-600">
                        Press <kbd className="px-2 py-1 bg-blue-100 rounded text-xs">Enter</kbd> to send
                      </span>
                      <button
                        onClick={handleEnterKey}
                        className="px-3 py-1 bg-blue-600 text-white text-sm rounded hover:bg-blue-700"
                      >
                        Send & Clear
                      </button>
                    </>
                  )}
                  {/* MediaRecorder handles continuous recording automatically */}
                </div>
              )}
            </div>
          </div>

          <div className="h-[calc(100%-60px)] overflow-y-auto">
            {transcription.length === 0 ? (
              <div className="flex items-center justify-center h-full">
                <div className="text-center">
                  <Mic className="h-12 w-12 text-gray-400 mx-auto mb-4" />
                  <p className="text-gray-500">
                    Live meeting transcription will appear here once the session starts
                  </p>
                </div>
              </div>
            ) : (
              <div className="p-4 bg-gray-50 rounded-lg">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs text-gray-500">
                    {transcription.length > 0 ? 'Current conversation' : 'Ready to listen'}
                  </span>
                  {transcription.length > 0 && (
                    <span className="text-xs text-blue-600 bg-blue-100 px-2 py-1 rounded">
                      Press Enter to send & clear
                    </span>
                  )}
                </div>
                <p className="text-gray-900 leading-relaxed">
                  {transcription.map((entry, index) => (
                    <span key={entry.id} className={entry.isFinal ? '' : 'italic text-gray-600'}>
                      {entry.text}
                      {!entry.isFinal && <span className="text-yellow-500 animate-pulse">...</span>}
                      {index < transcription.length - 1 && ' '}
                    </span>
                  ))}
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Middle Panel - AI Chat */}
        <div className="flex-1 bg-white border-r border-gray-200 flex flex-col">
           <div className="flex items-center justify-between p-6 border-b border-gray-200">
             <h2 className="text-lg font-semibold text-gray-900 flex items-center">
               <Bot className="h-5 w-5 mr-2" />
               AI Chat
               {conversationState.turn > 0 && (
                 <span className="ml-3 px-2 py-1 bg-blue-100 text-blue-800 text-xs rounded-full">
                   Turn {conversationState.turn} • {conversationState.conversationFlow === 'initial' ? 'Starting' : 'Follow-up'}
                 </span>
               )}
             </h2>
             <div className="flex space-x-2">
               {transcription.length > 0 && (
                 <button
                   onClick={handleEnterKey}
                   className="px-3 py-1 bg-green-600 text-white text-sm rounded hover:bg-green-700 flex items-center space-x-1"
                 >
                   <Send className="h-3 w-3" />
                   <span>Send Transcript</span>
                 </button>
               )}
             </div>
           </div>

          {/* Chat Messages */}
          <div className="flex-1 overflow-y-auto p-6">
            {chatMessages.length === 0 ? (
              <div className="flex items-center justify-center h-full">
                <div className="text-center">
                  <Bot className="h-12 w-12 text-gray-400 mx-auto mb-4" />
                  <p className="text-gray-500 mb-2">
                    Start a conversation by speaking and pressing <kbd className="px-2 py-1 bg-gray-200 rounded text-sm">Enter</kbd>
                  </p>
                  <p className="text-gray-500">
                    Or ask a question below
                  </p>
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                {chatMessages.map((msg) => (
                  <ChatMessage
                    key={msg.id}
                    message={msg.message}
                    isUser={msg.isUser}
                    timestamp={msg.timestamp}
                  />
                ))}
                {isGeneratingResponse && (
                  <div className="flex justify-start">
                    <div className="flex items-center space-x-2 text-gray-500">
                      <Bot className="h-4 w-4" />
                      <span className="text-sm">AI is thinking...</span>
                      <div className="flex space-x-1">
                        <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"></div>
                        <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{animationDelay: '0.1s'}}></div>
                        <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{animationDelay: '0.2s'}}></div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Chat Input */}
          <div className="p-6 border-t border-gray-200">
            <div className="flex space-x-2">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && !isGeneratingResponse && handleManualQuestion()}
                placeholder="Ask a question about the conversation..."
                className="flex-1 input-field"
                disabled={isGeneratingResponse}
              />
              <button
                onClick={handleManualQuestion}
                disabled={isGeneratingResponse || !question.trim()}
                className="btn-primary flex items-center disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Send className="h-4 w-4" />
              </button>
            </div>
            
             <div className="mt-3 p-3 bg-gray-50 rounded-lg">
               <p className="text-sm text-gray-600">
                 Chat with <strong>{assistant?.name}</strong> - AI remembers our conversation and provides contextual responses
               </p>
               {conversationState.topics.length > 0 && (
                 <div className="mt-2">
                   <p className="text-xs text-gray-500 mb-1">Topics discussed:</p>
                   <div className="flex flex-wrap gap-1">
                     {conversationState.topics.slice(-5).map((topic, index) => (
                       <span key={index} className="px-2 py-1 bg-blue-100 text-blue-700 text-xs rounded">
                         {topic}
                       </span>
                     ))}
                   </div>
                 </div>
               )}
             </div>
          </div>
        </div>

        {/* Right Panel - Session Settings */}
        <div className="w-80 bg-white p-6">
          <div className="mb-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-2">{assistant.name}</h3>
            <p className="text-sm text-gray-600">{assistant.description}</p>
          </div>
          
          <div className="space-y-6">
            <div>
              <h4 className="text-sm font-semibold text-gray-900 mb-3 flex items-center">
                <Settings className="h-4 w-4 mr-2" />
                Session Settings
              </h4>
              
              <div className="space-y-4">
                {/* Microphone Access */}
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className="text-sm font-medium text-gray-700">Microphone Access</label>
                    <span className={`px-2 py-1 rounded-full text-xs font-medium ${
                      microphoneAccess 
                        ? 'bg-green-100 text-green-800' 
                        : 'bg-red-100 text-red-800'
                    }`}>
                      {microphoneAccess ? 'Required' : 'Required'}
                    </span>
                  </div>
                  <p className="text-xs text-gray-600 mb-2">
                    Enables audio capture for real-time transcription and contextual analysis of meeting conversations
                  </p>
                  <button
                    className={`w-full py-2 px-3 rounded-lg flex items-center justify-center space-x-2 ${
                      microphoneAccess
                        ? 'bg-green-100 text-green-800 border border-green-200'
                        : 'bg-red-100 text-red-800 border border-red-200'
                    }`}
                    onClick={requestMicrophoneAccess}
                  >
                    <Mic className="h-4 w-4" />
                    <span>{microphoneAccess ? 'Access Granted' : 'Grant Access'}</span>
                  </button>
                </div>

                {/* Screen Share */}
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className="text-sm font-medium text-gray-700">Screen Share</label>
                    <span className="px-2 py-1 rounded-full text-xs font-medium bg-gray-100 text-gray-800">
                      Optional
                    </span>
                  </div>
                  <p className="text-xs text-gray-600 mb-2">
                    Displays shared screen content within this space, providing visual context of the meeting
                  </p>
                  <button
                    className="w-full py-2 px-3 rounded-lg flex items-center justify-center space-x-2 bg-gray-100 text-gray-800 border border-gray-200 hover:bg-gray-200"
                  >
                    <Monitor className="h-4 w-4" />
                    <span>Share Screen</span>
                  </button>
                </div>

                {/* Session Limit */}
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className="text-sm font-medium text-gray-700">Session Limit</label>
                    <span className="px-2 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
                      {sessionLimit} mins
                    </span>
                  </div>
                  <p className="text-xs text-gray-600 mb-2">
                    Sets maximum duration before automatic pause — can be extended during active sessions as needed
                  </p>
                  <input
                    type="range"
                    min="5"
                    max="120"
                    value={sessionLimit}
                    onChange={(e) => setSessionLimit(parseInt(e.target.value))}
                    className="w-full"
                  />
                  <div className="flex justify-between text-xs text-gray-500 mt-1">
                    <span>5m</span>
                    <span>120m</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
          
          <div className="mt-8 space-y-3">
            {sessionActive ? (
              <>
                <button
                  onClick={stopSession}
                  className="w-full btn-danger flex items-center justify-center space-x-2"
                >
                  <Square className="h-4 w-4" />
                  <span>End Session</span>
                </button>
                <button
                  onClick={clearChatHistory}
                  className="w-full bg-gray-100 text-gray-700 hover:bg-gray-200 flex items-center justify-center space-x-2 py-2 px-4 rounded-lg"
                >
                  <X className="h-4 w-4" />
                  <span>Clear Chat History</span>
                </button>
              </>
            ) : (
              <button
                onClick={startSession}
                disabled={!microphoneAccess}
                className="w-full btn-primary flex items-center justify-center space-x-2 disabled:opacity-50"
              >
                <Play className="h-4 w-4" />
                <span>Start Session</span>
              </button>
            )}
            
            <button
              onClick={() => navigate('/')}
              className="w-full btn-secondary flex items-center justify-center space-x-2"
            >
              <X className="h-4 w-4" />
              <span>Leave Space</span>
            </button>
          </div>
        </div>
      </div>

      {/* Training Confirmation Modal */}
      {showTrainingConfirmation && trainingDetails && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-4xl w-full mx-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-2xl font-bold text-green-600 flex items-center">
                <Bot className="h-6 w-6 mr-2" />
                Assistant Training Complete!
              </h2>
              <button
                onClick={() => setShowTrainingConfirmation(false)}
                className="text-gray-400 hover:text-gray-600"
              >
                <X className="h-6 w-6" />
              </button>
            </div>

            <div className="space-y-6">
              {/* Assistant Details */}
              <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                <h3 className="text-lg font-semibold text-blue-900 mb-3">Your Assistant Configuration</h3>
                <div className="grid grid-cols-2 gap-4 text-sm">
                  <div>
                    <span className="font-medium text-blue-800">Name:</span>
                    <span className="ml-2 text-blue-700">{trainingDetails.assistant.name}</span>
                  </div>
                  <div>
                    <span className="font-medium text-blue-800">Model:</span>
                    <span className="ml-2 text-blue-700">{trainingDetails.assistant.model_name}</span>
                  </div>
                  {trainingDetails.assistant.interview_type && (
                    <div>
                      <span className="font-medium text-blue-800">Interview Type:</span>
                      <span className="ml-2 text-blue-700 capitalize">{trainingDetails.assistant.interview_type}</span>
                    </div>
                  )}
                  {trainingDetails.assistant.difficulty_level && (
                    <div>
                      <span className="font-medium text-blue-800">Difficulty:</span>
                      <span className="ml-2 text-blue-700 capitalize">{trainingDetails.assistant.difficulty_level}</span>
                    </div>
                  )}
                  {trainingDetails.assistant.industry_focus && (
                    <div>
                      <span className="font-medium text-blue-800">Industry:</span>
                      <span className="ml-2 text-blue-700 capitalize">{trainingDetails.assistant.industry_focus}</span>
                    </div>
                  )}
                  {trainingDetails.assistant.company_type && (
                    <div>
                      <span className="font-medium text-blue-800">Company Type:</span>
                      <span className="ml-2 text-blue-700 capitalize">{trainingDetails.assistant.company_type}</span>
                    </div>
                  )}
                </div>
              </div>

              {/* Training Prompt */}
              <div className="bg-green-50 border border-green-200 rounded-lg p-4">
                <h3 className="text-lg font-semibold text-green-900 mb-3">Trained Prompt (What the AI knows)</h3>
                <div className="bg-white border border-green-300 rounded p-3 text-sm text-gray-700 max-h-60 overflow-y-auto">
                  <pre className="whitespace-pre-wrap font-mono text-xs leading-relaxed">
                    {trainingDetails.trainedPrompt}
                  </pre>
                </div>
              </div>

              {/* AI Response Preview */}
              <div className="bg-purple-50 border border-purple-200 rounded-lg p-4">
                <h3 className="text-lg font-semibold text-purple-900 mb-3">AI Response Preview</h3>
                <div className="bg-white border border-purple-300 rounded p-3">
                  <p className="text-gray-700">{aiResponse}</p>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex justify-end space-x-3">
                <button
                  onClick={() => setShowTrainingConfirmation(false)}
                  className="px-6 py-2 bg-gray-200 text-gray-800 rounded-lg hover:bg-gray-300 transition-colors"
                >
                  Close
                </button>
                <button
                  onClick={() => setShowTrainingConfirmation(false)}
                  className="px-6 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors flex items-center"
                >
                  <Play className="h-4 w-4 mr-2" />
                  Start Interview
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default InterviewSession;
