import React, { useState, useEffect, useRef } from 'react';
import { chatAPI } from '../services/api';
import voiceService from '../services/voiceService';
import { 
  Send, 
  Mic, 
  MicOff, 
  Volume2, 
  VolumeX, 
  MessageSquare, 
  Plus,
  Trash2,
  Loader2
} from 'lucide-react';

const Chat = () => {
  const [sessions, setSessions] = useState([]);
  const [currentSession, setCurrentSession] = useState(null);
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [interimTranscript, setInterimTranscript] = useState('');
  const [error, setError] = useState('');
  
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    fetchSessions();
  }, []);

  useEffect(() => {
    if (currentSession) {
      fetchMessages(currentSession.id);
    }
  }, [currentSession]);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const fetchSessions = async () => {
    try {
      const response = await chatAPI.getSessions();
      setSessions(response.data);
      if (response.data.length > 0 && !currentSession) {
        setCurrentSession(response.data[0]);
      }
    } catch (error) {
      console.error('Error fetching sessions:', error);
    }
  };

  const fetchMessages = async (sessionId) => {
    try {
      const response = await chatAPI.getSessionMessages(sessionId);
      setMessages(response.data);
    } catch (error) {
      console.error('Error fetching messages:', error);
    }
  };

  const createNewSession = async () => {
    try {
      const response = await chatAPI.createSession('New Interview Session');
      const newSession = response.data;
      setSessions(prev => [newSession, ...prev]);
      setCurrentSession(newSession);
      setMessages([]);
    } catch (error) {
      console.error('Error creating session:', error);
    }
  };

  const deleteSession = async (sessionId) => {
    if (window.confirm('Are you sure you want to delete this session?')) {
      try {
        await chatAPI.deleteSession(sessionId);
        setSessions(prev => prev.filter(s => s.id !== sessionId));
        if (currentSession?.id === sessionId) {
          const remainingSessions = sessions.filter(s => s.id !== sessionId);
          setCurrentSession(remainingSessions.length > 0 ? remainingSessions[0] : null);
        }
      } catch (error) {
        console.error('Error deleting session:', error);
      }
    }
  };

  const sendMessage = async (content, isVoice = false) => {
    if (!content.trim() || isLoading) return;

    setIsLoading(true);
    setError('');

    try {
      const response = await chatAPI.sendMessage({
        content: content.trim(),
        is_voice: isVoice,
        session_id: currentSession?.id
      });

      const { user_message, assistant_message, session } = response.data;
      
      setMessages(prev => [...prev, user_message, assistant_message]);
      
      if (!currentSession) {
        setCurrentSession(session);
        setSessions(prev => [session, ...prev]);
      }
    } catch (error) {
      setError('Failed to send message. Please try again.');
      console.error('Error sending message:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendMessage(inputMessage);
    setInputMessage('');
  };

  const handleVoiceRecording = () => {
    if (isRecording) {
      voiceService.stopRecording();
      setIsRecording(false);
      setInterimTranscript('');
      return;
    }

    if (!voiceService.isSupported()) {
      setError('Voice recording is not supported in your browser');
      return;
    }

    setIsRecording(true);
    setError('');

    voiceService.startRecording(
      (result) => {
        if (result.isFinal) {
          setInterimTranscript('');
          if (result.final.trim()) {
            sendMessage(result.final, true);
          }
          setIsRecording(false);
        } else {
          setInterimTranscript(result.interim);
        }
      },
      (error) => {
        setError(`Voice recording error: ${error}`);
        setIsRecording(false);
        setInterimTranscript('');
      }
    );
  };

  const speakMessage = (text) => {
    if (isSpeaking) {
      voiceService.stopSpeaking();
      setIsSpeaking(false);
      return;
    }

    voiceService.speak(text, () => {
      setIsSpeaking(false);
    });
    setIsSpeaking(true);
  };

  const TypingIndicator = () => (
    <div className="flex items-center space-x-1 text-gray-500">
      <span>AI is typing</span>
      <div className="flex space-x-1">
        <div className="typing-indicator"></div>
        <div className="typing-indicator"></div>
        <div className="typing-indicator"></div>
      </div>
    </div>
  );

  return (
    <div className="h-[calc(100vh-8rem)] flex flex-col">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Interview Practice</h1>
          <p className="text-gray-600">Practice with our AI interview coach</p>
        </div>
        <button
          onClick={createNewSession}
          className="btn-primary flex items-center"
        >
          <Plus className="h-4 w-4 mr-2" />
          New Session
        </button>
      </div>

      <div className="flex-1 flex bg-white rounded-lg shadow-sm border border-gray-200 overflow-hidden">
        {/* Sessions Sidebar */}
        <div className="w-64 border-r border-gray-200 bg-gray-50 flex flex-col">
          <div className="p-4 border-b border-gray-200">
            <h2 className="font-semibold text-gray-900">Sessions</h2>
          </div>
          <div className="flex-1 overflow-y-auto">
            {sessions.map((session) => (
              <div
                key={session.id}
                className={`p-3 border-b border-gray-200 cursor-pointer hover:bg-gray-100 ${
                  currentSession?.id === session.id ? 'bg-primary-50 border-primary-200' : ''
                }`}
                onClick={() => setCurrentSession(session)}
              >
                <div className="flex items-center justify-between">
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-gray-900 truncate">
                      {session.session_name}
                    </p>
                    <p className="text-xs text-gray-500">
                      {session.message_count} messages
                    </p>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      deleteSession(session.id);
                    }}
                    className="p-1 text-gray-400 hover:text-red-600"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Chat Area */}
        <div className="flex-1 flex flex-col">
          {currentSession ? (
            <>
              {/* Messages */}
              <div className="flex-1 overflow-y-auto p-4 space-y-4">
                {messages.length === 0 ? (
                  <div className="text-center py-12">
                    <MessageSquare className="h-16 w-16 text-gray-400 mx-auto mb-4" />
                    <h3 className="text-lg font-medium text-gray-900 mb-2">
                      Start your interview practice
                    </h3>
                    <p className="text-gray-500 mb-6">
                      Ask me any interview question or tell me about a topic you'd like to practice
                    </p>
                    <div className="space-y-2">
                      <p className="text-sm text-gray-600">Try asking:</p>
                      <div className="space-y-1">
                        <button
                          onClick={() => sendMessage("Tell me about yourself")}
                          className="block mx-auto text-sm text-primary-600 hover:text-primary-700"
                        >
                          "Tell me about yourself"
                        </button>
                        <button
                          onClick={() => sendMessage("Explain a challenging project you worked on")}
                          className="block mx-auto text-sm text-primary-600 hover:text-primary-700"
                        >
                          "Explain a challenging project you worked on"
                        </button>
                        <button
                          onClick={() => sendMessage("What are your strengths and weaknesses?")}
                          className="block mx-auto text-sm text-primary-600 hover:text-primary-700"
                        >
                          "What are your strengths and weaknesses?"
                        </button>
                      </div>
                    </div>
                  </div>
                ) : (
                  messages.map((message) => (
                    <div
                      key={message.id}
                      className={`chat-message ${message.role}`}
                    >
                      <div className="flex items-start space-x-3">
                        <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
                          message.role === 'user' 
                            ? 'bg-primary-600 text-white' 
                            : 'bg-gray-600 text-white'
                        }`}>
                          {message.role === 'user' ? 'U' : 'AI'}
                        </div>
                        <div className="flex-1">
                          <div className="flex items-center space-x-2 mb-1">
                            <span className="text-sm font-medium text-gray-900">
                              {message.role === 'user' ? 'You' : 'AI Interview Coach'}
                            </span>
                            {message.is_voice && (
                              <span className="text-xs text-gray-500">🎤 Voice</span>
                            )}
                          </div>
                          <p className="text-gray-700 whitespace-pre-wrap">{message.content}</p>
                          {message.role === 'assistant' && (
                            <button
                              onClick={() => speakMessage(message.content)}
                              className="mt-2 p-1 text-gray-400 hover:text-primary-600"
                            >
                              {isSpeaking ? (
                                <VolumeX className="h-4 w-4" />
                              ) : (
                                <Volume2 className="h-4 w-4" />
                              )}
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  ))
                )}
                
                {isLoading && (
                  <div className="chat-message assistant">
                    <div className="flex items-start space-x-3">
                      <div className="flex-shrink-0 w-8 h-8 rounded-full bg-gray-600 text-white flex items-center justify-center">
                        AI
                      </div>
                      <div className="flex-1">
                        <TypingIndicator />
                      </div>
                    </div>
                  </div>
                )}
                
                {interimTranscript && (
                  <div className="chat-message user">
                    <div className="flex items-start space-x-3">
                      <div className="flex-shrink-0 w-8 h-8 rounded-full bg-primary-600 text-white flex items-center justify-center">
                        U
                      </div>
                      <div className="flex-1">
                        <p className="text-gray-700 italic">{interimTranscript}</p>
                      </div>
                    </div>
                  </div>
                )}
                
                <div ref={messagesEndRef} />
              </div>

              {/* Error Message */}
              {error && (
                <div className="px-4 py-2 bg-red-50 border-t border-red-200">
                  <p className="text-sm text-red-600">{error}</p>
                </div>
              )}

              {/* Input Area */}
              <div className="border-t border-gray-200 p-4">
                <form onSubmit={handleSubmit} className="flex items-end space-x-3">
                  <div className="flex-1">
                    <textarea
                      ref={inputRef}
                      value={inputMessage}
                      onChange={(e) => setInputMessage(e.target.value)}
                      placeholder="Ask me any interview question..."
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent resize-none"
                      rows={1}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' && !e.shiftKey) {
                          e.preventDefault();
                          handleSubmit(e);
                        }
                      }}
                    />
                  </div>
                  <div className="flex space-x-2">
                    <button
                      type="button"
                      onClick={handleVoiceRecording}
                      disabled={isLoading}
                      className={`p-2 rounded-lg transition-colors ${
                        isRecording
                          ? 'bg-red-100 text-red-600 hover:bg-red-200'
                          : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                      } disabled:opacity-50`}
                    >
                      {isRecording ? (
                        <MicOff className="h-5 w-5" />
                      ) : (
                        <Mic className="h-5 w-5" />
                      )}
                    </button>
                    <button
                      type="submit"
                      disabled={!inputMessage.trim() || isLoading}
                      className="p-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      {isLoading ? (
                        <Loader2 className="h-5 w-5 animate-spin" />
                      ) : (
                        <Send className="h-5 w-5" />
                      )}
                    </button>
                  </div>
                </form>
                
                {isRecording && (
                  <div className="mt-2 text-center">
                    <div className="inline-flex items-center space-x-2 text-red-600">
                      <div className="w-2 h-2 bg-red-600 rounded-full voice-recording"></div>
                      <span className="text-sm">Recording...</span>
                    </div>
                  </div>
                )}
              </div>
            </>
          ) : (
            <div className="flex-1 flex items-center justify-center">
              <div className="text-center">
                <MessageSquare className="h-16 w-16 text-gray-400 mx-auto mb-4" />
                <h3 className="text-lg font-medium text-gray-900 mb-2">
                  No active session
                </h3>
                <p className="text-gray-500 mb-6">
                  Create a new session to start practicing
                </p>
                <button
                  onClick={createNewSession}
                  className="btn-primary flex items-center mx-auto"
                >
                  <Plus className="h-4 w-4 mr-2" />
                  Start New Session
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default Chat;



