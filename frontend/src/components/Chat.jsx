// ONLY CHANGES MARKED WITH ✅

import React, { useState, useEffect, useRef } from 'react';
import { useAuth } from './AuthContext';
import {
  Send,
  Plus,
  LogOut,
  Upload,
  PanelLeftClose,
  PanelLeftOpen,
  Sparkles,
  FileText
} from 'lucide-react';
import { toast } from 'react-toastify';
import './Chat.css';

const Chat = () => {
  const { user, logout, loading } = useAuth();
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [conversations, setConversations] = useState([]);
  const [currentConversationId, setCurrentConversationId] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const messagesEndRef = useRef(null);

  const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  useEffect(() => {
    if (user) {
      loadConversations();
    }
  }, [user]);

  useEffect(() => {
    if (currentConversationId) {
      loadMessages(currentConversationId);
    } else {
      setMessages([]);
    }
  }, [currentConversationId]);

  const loadConversations = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/conversations?user_id=${user.id}`);
      if (response.ok) {
        const data = await response.json();
        setConversations(data);
      }
    } catch (error) {
      console.error('Error loading conversations:', error);
    }
  };

  const loadMessages = async (conversationId) => {
    try {
      const response = await fetch(`${API_BASE_URL}/conversations/${conversationId}/messages`);
      if (response.ok) {
        const data = await response.json();
        setMessages(data.map(msg => ({
          id: msg.id,
          role: msg.role,
          content: msg.content,
          timestamp: msg.created_at
        })));
      }
    } catch (error) {
      console.error('Error loading messages:', error);
    }
  };

  const ensureConversation = async (seedTitle = 'New Chat') => {
    if (currentConversationId) return currentConversationId;

    const response = await fetch(
      `${API_BASE_URL}/conversations?user_id=${user.id}&title=${encodeURIComponent(seedTitle)}`,
      { method: 'POST' }
    );

    if (!response.ok) {
      throw new Error('Failed to create conversation');
    }

    const newConv = await response.json();

    setConversations(prev => [newConv, ...prev]);
    setCurrentConversationId(newConv.id);
    setMessages([]);
    setUploadedFiles([]);

    return newConv.id;
  };

  // ✅ FIXED NEW CHAT COMPLETELY
  const createNewConversation = async () => {
    try {
      // ✅ 1. CLEAR EVERYTHING FIRST
      setMessages([]);
      setCurrentConversationId(null);
      setUploadedFiles([]);

      // ✅ 2. CREATE NEW CONVERSATION
      const response = await fetch(
        `${API_BASE_URL}/conversations?user_id=${user.id}&title=New Chat`,
        { method: 'POST' }
      );

      if (!response.ok) throw new Error("Failed");

      const newConv = await response.json();

      // ✅ 3. SET NEW CONVERSATION ID
      setCurrentConversationId(newConv.id);

      // ✅ 4. ADD TO TOP
      setConversations(prev => [newConv, ...prev]);

      // ✅ 5. CLOSE SIDEBAR (UI)
      setSidebarOpen(false);

    } catch (error) {
      console.error('Error creating conversation:', error);
      toast.error('Failed to create new conversation');
    }
  };

  const handleSend = async () => {
    if (!input.trim() || !user) return;

    const userMessage = {
      role: 'user',
      content: input.trim(),
      timestamp: new Date().toISOString()
    };

    setMessages(prev => [...prev, userMessage]);
    const messageToSend = input.trim();
    setInput('');
    setIsTyping(true);

    try {
      const requestBody = {
        message: messageToSend,
        user_id: String(user.id),

        // ✅ FIX: DO NOT REUSE OLD CHAT
        conversation_id: currentConversationId || undefined
      };

      const response = await fetch(`${API_BASE_URL}/chat/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(requestBody)
      });

      const result = await response.json();

      const aiMessage = {
        id: result.message_id,
        role: 'assistant',
        content: result.response,
        timestamp: new Date().toISOString()
      };

      setMessages(prev => [...prev, aiMessage]);

      // ✅ FIX: SET NEW CONVERSATION FROM BACKEND
      if (!currentConversationId && result.conversation_id) {
        setCurrentConversationId(result.conversation_id);
        await loadConversations();
      }

    } catch (error) {
      toast.error('Failed to send message');
      setMessages(prev => prev.slice(0, -1));
    } finally {
      setIsTyping(false);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleFileUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    try {
      const activeConversationId = await ensureConversation('Docs Chat');

      const response = await fetch(
        `${API_BASE_URL}/upload?user_id=${user.id}&conversation_id=${activeConversationId}`,
        {
          method: 'POST',
          body: formData
        }
      );

      if (response.ok) {
        setUploadedFiles(prev => [...prev, file]);
        toast.success('File uploaded');
      } else {
        throw new Error();
      }
    } catch {
      toast.error('Upload failed');
    }
  };

  const formatDate = (isoLike) => {
    if (!isoLike) return '';
    const value = new Date(isoLike);
    return value.toLocaleDateString([], { month: 'short', day: 'numeric' });
  };

  if (loading) return <div className="loading-state">Loading...</div>;
  if (!user) return <div className="loading-state">Please login</div>;

  return (
    <div className="chat-app">
      <div className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-header">
          <h3>Chats</h3>
          <button className="sidebar-toggle-btn" onClick={() => setSidebarOpen(false)}>
            <PanelLeftClose size={18} />
          </button>
        </div>

        <button className="new-chat-btn" onClick={createNewConversation}>
          <Plus size={18} /> New Chat
        </button>

        <div className="conversations-list">
          {conversations.map(conv => (
            <button
              key={conv.id}
              type="button"
              className={`conversation-item ${currentConversationId === conv.id ? 'active' : ''}`}
              onClick={() => setCurrentConversationId(conv.id)}
            >
              <span>{conv.title || 'New Chat'}</span>
              <small>{formatDate(conv.updated_at)}</small>
            </button>
          ))}
        </div>

        <div className="sidebar-footer">
          <div className="user-pill">{user.email}</div>
          <button className="logout-btn" onClick={logout}>
            <LogOut size={18} />
            Logout
          </button>
        </div>
      </div>

      <div className="main-chat">
        <div className="chat-header">
          <button className="sidebar-toggle-btn" onClick={() => setSidebarOpen(!sidebarOpen)}>
            {sidebarOpen ? <PanelLeftClose size={18} /> : <PanelLeftOpen size={18} />}
          </button>
          <div>
            <h2>AI Conversation Studio</h2>
            <p>Talk naturally, upload PDFs, and keep topic-based history.</p>
          </div>
        </div>

        <div className="chat-messages">
          {messages.length === 0 ? (
            <div className="empty-state">
              <Sparkles size={28} />
              <h3>Start a stunning new conversation</h3>
              <p>Ask anything, upload PDFs for context, and your chat title is generated from your topic.</p>
            </div>
          ) : (
            messages.map((msg, i) => (
              <div key={i} className={`message-row ${msg.role === 'user' ? 'user' : 'assistant'}`}>
                <div className="message-bubble">{msg.content}</div>
              </div>
            ))
          )}
          {isTyping && (
            <div className="message-row assistant">
              <div className="message-bubble typing-bubble">Thinking...</div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {uploadedFiles.length > 0 && (
          <div className="uploads-strip">
            {uploadedFiles.map((file, idx) => (
              <span key={`${file.name}-${idx}`} className="file-chip">
                <FileText size={14} />
                {file.name}
              </span>
            ))}
          </div>
        )}

        <div className="chat-input-area">
          <label className="upload-btn" title="Upload PDF">
            <Upload size={18} />
            <input type="file" accept=".pdf" onChange={handleFileUpload} hidden />
          </label>

          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyPress}
            placeholder="Type your message... (Enter to send, Shift+Enter for next line)"
          />

          <button className="send-btn" onClick={handleSend} disabled={!input.trim() || isTyping}>
            <Send size={18} />
          </button>
        </div>
      </div>
    </div>
  );
};

export default Chat;