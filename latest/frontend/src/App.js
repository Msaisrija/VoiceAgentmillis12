import React, { useState, useEffect } from 'react';
import axios from 'axios';
import Tabs from './components/Tabs';
import WebCall from './components/WebCall';
import PhoneCall from './components/PhoneCall';
import Chat from './components/Chat';
import CallHistory from './components/CallHistory';

const BACKEND_URL = 'http://localhost:8000';

const App = () => {
  const [activeTab, setActiveTab] = useState('webcall');
  const [config, setConfig] = useState(null);
  const [logs, setLogs] = useState([]);

  const addLog = (msg) => {
    setLogs((prev) => [...prev, `${new Date().toLocaleTimeString()} - ${msg}`]);
  };

  useEffect(() => {
    const loadConfig = async () => {
      try {
        // addLog('Loading configuration...');
        const response = await axios.get(`${BACKEND_URL}/config`);
        setConfig(response.data);
        // addLog('Configuration loaded successfully');
        // addLog(`Agent ID: ${response.data.agent_id}`);
      } catch (error) {
        // addLog(`Error loading configuration: ${error.message}`);
        console.error('Configuration error:', error);
      }
    };
    loadConfig();
  }, []);

  return (
    <div className="container">
      <h1>VoltusAI Call & Chat System</h1>
      <Tabs activeTab={activeTab} setActiveTab={setActiveTab} />
      <div className="tab-content active" style={{ display: activeTab === 'webcall' ? 'block' : 'none' }}>
        <WebCall config={config} addLog={addLog} />
      </div>
      <div className="tab-content" style={{ display: activeTab === 'phone' ? 'block' : 'none' }}>
        <PhoneCall config={config} addLog={addLog} />
      </div>
      <div className="tab-content" style={{ display: activeTab === 'chat' ? 'block' : 'none' }}>
        <Chat config={config} addLog={addLog} />
      </div>
      <div className="tab-content" style={{ display: activeTab === 'history' ? 'block' : 'none' }}>
        <CallHistory addLog={addLog} />
      </div>
      <div className="logs">
        {logs.map((log, index) => (
          <div key={index} className="log-entry">{log}</div>
        ))}
      </div>
    </div>
  );
};

export default App;