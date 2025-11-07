import React, { useState, useEffect, useRef } from 'react';

const WebCall = ({ config, addLog }) => {
  const [status, setStatus] = useState('Ready');
  const [isCallActive, setIsCallActive] = useState(false);
  const millisClientRef = useRef(null);

  const loadMillisSDK = async () => {
    try {
      // addLog('Attempting to load Millis SDK...');
      const module = await import('https://esm.sh/@millisai/web-sdk@1.0.16');
      // addLog('Millis SDK loaded successfully');
      return module.default;
    } catch (e) {
      // addLog(`SDK load failed: ${e.message}`);
      setStatus(`Error: SDK failed to load - ${e.message}`);
      return null;
    }
  };

  useEffect(() => {
    // Wait for config to be loaded before initializing
    if (!config) {
      setStatus('Loading configuration...');
      return;
    }

    if (!config.public_key || !config.agent_id) {
      addLog('Error: Missing config, public_key, or agent_id');
      setStatus('Error: Configuration not loaded');
      return;
    }

    // addLog(`Config loaded: public_key=${config.public_key.slice(0, 10)}..., agent_id=${config.agent_id}`);
    setStatus('Ready');
    
    loadMillisSDK().then((Millis) => {
      if (Millis) {
        try {
          millisClientRef.current = Millis.createClient({ publicKey: config.public_key });
          if (!millisClientRef.current) {
            addLog('Error: Failed to create Millis client');
            setStatus('Error: Failed to create client');
            return;
          }
          // addLog('Millis client initialized');
          millisClientRef.current.on('onready', () => {
            setStatus('Connected - Speak now!');
            setIsCallActive(true);
            addLog('Web call connected');
          });
          millisClientRef.current.on('onsessionend', () => {
            addLog('Session ended');
            setStatus('Ready');
            setIsCallActive(false);
          });
          millisClientRef.current.on('onclose', () => {
            addLog('Connection closed');
            setStatus('Ready');
            setIsCallActive(false);
          });
          millisClientRef.current.on('onresponsetext', (t, p) => {
            if (p.is_final) addLog(`Agent: ${t}`);
          });
          millisClientRef.current.on('ontranscript', (t, p) => {
            if (p.is_final) addLog(`You: ${t}`);
          });
        } catch (e) {
          addLog(`Client initialization failed: ${e.message}`);
          setStatus(`Error: Client initialization failed - ${e.message}`);
        }
      } else {
        setStatus('Error: SDK not loaded');
      }
    });
  }, [config]);

  const startWebCall = async () => {
    if (isCallActive) {
      addLog('Web call already active');
      return;
    }
    if (!millisClientRef.current) {
      addLog('Error: Millis client not initialized');
      setStatus('Error: Client not initialized');
      return;
    }
    setIsCallActive(true);
    setStatus('Connecting...');
    addLog('Starting web call...');
    try {
      await millisClientRef.current.start({ agent: { agent_id: config.agent_id } });
    } catch (e) {
      addLog(`Call start failed: ${e.message}`);
      setStatus(`Error: ${e.message}`);
      setIsCallActive(false);
    }
  };

  const stopWebCall = () => {
    if (millisClientRef.current) {
      addLog('Stopping web call...');
      millisClientRef.current.stop();
      setStatus('Ready');
      setIsCallActive(false);
    } else {
      addLog('Error: No active call to stop');
    }
  };

  return (
    <div className="section">
      <h2>Web Call</h2>
      <p className="description">Talk to the AI agent directly through your browser</p>
      <div className={`status ${status === 'Ready' ? '' : status.includes('Error') ? 'error' : status.includes('Connecting') ? 'calling' : 'active'}`}>
        {status}
      </div>
      <div className="controls">
        <button className="btn btn-success" onClick={startWebCall} disabled={!config || isCallActive}>
          Start Web Call
        </button>
        <button className="btn btn-danger" onClick={stopWebCall} disabled={!isCallActive}>
          Stop Web Call
        </button>
      </div>
    </div>
  );
};

export default WebCall;