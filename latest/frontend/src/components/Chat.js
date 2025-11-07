import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';

const BACKEND_URL = 'http://localhost:8000';

const Chat = ({ config, addLog }) => {
  // Messages state: stores both display info (text, sender) and API format (role, content)
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const sendChat = async () => {
    if (!input.trim()) {
      addLog('sendChat: Empty message, not sending');
      return;
    }
    if (!config || !config.agent_id) {
      addLog('sendChat: Error: Configuration not loaded yet');
      setMessages((prev) => [...prev, { text: 'Please wait for the system to initialize', sender: 'agent', role: 'assistant', content: 'Please wait for the system to initialize' }]);
      return;
    }
    
    const userMessage = input.trim();
    const currentInput = userMessage;
    
    try {
      addLog('sendChat: Sending message: ' + currentInput);
      
      // Build messages array with full conversation history for API
      // Convert current messages state to API format (exclude typing indicators)
      const apiMessages = messages
        .filter(msg => !msg.isTyping)
        .map(msg => ({
          role: msg.role || (msg.sender === 'user' ? 'user' : 'assistant'),
          content: msg.content || msg.text
        }));
      
      // Add current user message to API messages
      apiMessages.push({
        role: 'user',
        content: currentInput
      });
      
      // Add user message to state (for display)
      const userMsg = { 
        text: currentInput, 
        sender: 'user',
        role: 'user',
        content: currentInput
      };
      setMessages((prev) => [...prev, userMsg]);
      setInput('');
      
      // Add typing indicator
      setMessages((prev) => [...prev, { text: 'Typing...', sender: 'agent', isTyping: true }]);
      
      // Send request with full conversation history
      const response = await axios.post(
        `${BACKEND_URL}/api/chat`,
        { 
          agent_id: config.agent_id, 
          message: currentInput,
          messages: apiMessages
        }
      );
      
      // Remove typing indicator
      setMessages((prev) => prev.filter((msg) => !msg.isTyping));
      
      // Add agent response to state
      const agentMessage = response.data.message || 'No response';
      const agentMsg = {
        text: agentMessage,
        sender: 'agent',
        role: 'assistant',
        content: agentMessage
      };
      setMessages((prev) => [...prev, agentMsg]);
      addLog(`sendChat: Agent: ${agentMessage}`);
    } catch (e) {
      addLog(`sendChat: Chat error: ${e.message}`);
      setMessages((prev) => prev.filter((msg) => !msg.isTyping));
      const errorMsg = {
        text: `Error: Could not send message - ${e.message}`,
        sender: 'agent',
        role: 'assistant',
        content: `Error: Could not send message - ${e.message}`
      };
      setMessages((prev) => [...prev, errorMsg]);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter') {
      // addLog('sendChat: Enter key pressed');
      sendChat();
    }
  };

  return (
    <div className="section">
      <h2>Chat with Agent</h2>
      <div className="chat-messages">
        {messages.map((msg, index) => (
          <div key={index} className={`chat-bubble ${msg.sender} ${msg.isTyping ? 'typing' : ''}`}>
            {msg.text}
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>
      <div className="chat-input-area">
        <input
          id="chatInput"
          type="text"
          placeholder="Type a message..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyPress={handleKeyPress}
        />
        <button id="sendChat" className="btn btn-success" onClick={sendChat}>
          Send
        </button>
      </div>
    </div>
  );
};

export default Chat;