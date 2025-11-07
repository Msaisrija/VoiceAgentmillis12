import React, { useState } from 'react';
import axios from 'axios';

const BACKEND_URL = 'http://localhost:8000';

const CallHistory = ({ addLog }) => {
  const [history, setHistory] = useState(null);

  const refreshHistory = async () => {
    setHistory('loading');
    addLog('Loading call history...');
    try {
      const response = await axios.get(`${BACKEND_URL}/api/call-history`);
      const json = response.data;
      if (json.success && json.data.length > 0) {
        setHistory(json.data.slice(0, 10));
        addLog(`Loaded ${json.data.length} call records`);
      } else {
        setHistory([]);
        addLog('No call history available');
      }
    } catch (e) {
      setHistory('error');
      addLog(`History error: ${e.message}`);
    }
  };

  return (
    <div className="section">
      <h2>Recent Calls</h2>
      <button className="btn btn-secondary" onClick={refreshHistory}>
        Refresh
      </button>
      <div className="call-history">
        {history === 'loading' && <p className="loading">Loading...</p>}
        {history === 'error' && <p className="loading">Error loading history</p>}
        {history === null && <p className="loading">Click refresh to load call history</p>}
        {Array.isArray(history) && history.length === 0 && <p className="loading">No call history found</p>}
        {Array.isArray(history) && history.map((call, index) => (
          <div key={index} className="call-record">
            <p><strong>Call ID:</strong> {call.call_id}</p>
            <p><strong>Status:</strong> {call.call_status}</p>
            <p><strong>Time:</strong> {new Date(call.ts * 1000).toLocaleString()}</p>
          </div>
        ))}
      </div>
    </div>
  );
};

export default CallHistory;