import React, { useState } from 'react';
import axios from 'axios';

const BACKEND_URL = 'http://localhost:8000';

const PhoneCall = ({ config, addLog }) => {
  const [phoneNumber, setPhoneNumber] = useState('');
  const [countryCode, setCountryCode] = useState('+91');
  const [fromCountry, setFromCountry] = useState('in'); // 'us' or 'in'
  const [status, setStatus] = useState('Ready');
  const [callId, setCallId] = useState(null);
  const [calledNumber, setCalledNumber] = useState(null);

  const makePhoneCall = async () => {
    const fullNumber = countryCode + phoneNumber.trim();
    if (phoneNumber.length < 9) {
      alert('Invalid number - must be at least 9 digits');
      return;
    }
    setStatus('Calling...');
    addLog(`Calling ${fullNumber} from ${fromCountry.toUpperCase()}...`);
    try {
      const response = await axios.post(`${BACKEND_URL}/api/outbound-call`, {
        to_phone: fullNumber,
        from_country: fromCountry, // 'us' or 'in'
        agent_id: config?.agent_id,
      });
      const data = response.data;
      if (data.success) {
        setCallId(data.call_id);
        setCalledNumber(fullNumber);
        setStatus('In call');
        addLog(`Call initiated: ${data.call_id}`);
      } else {
        setStatus('Call failed');
        addLog(`Call failed: ${data.error || 'Unknown error'}`);
      }
    } catch (e) {
      setStatus('Error');
      addLog(`Call error: ${e.message}`);
    }
  };

  const terminateCall = async () => {
    addLog('Terminating call...');
    try {
      await axios.post(`${BACKEND_URL}/api/terminate-call`, { call_id: callId });
      setStatus('Ready');
      setCallId(null);
      setCalledNumber(null);
      addLog('Call terminated');
    } catch (e) {
      addLog(`Terminate error: ${e.message}`);
    }
  };

  return (
    <div className="section">
      <h2>Phone Call (Outbound)</h2>
      <p className="description">Agent will call a phone number</p>
      
      <div style={{ marginBottom: '16px' }}>
        <label style={{ display: 'block', marginBottom: '8px', fontWeight: '600' }}>Call From (Origin):</label>
        <select
          className="phone-input"
          style={{ width: '100%' }}
          value={fromCountry}
          onChange={(e) => setFromCountry(e.target.value)}
        >
          <option value="us">From US</option>
          <option value="in">From India</option>
        </select>
      </div>

      <div className="input-group">
        <label style={{ display: 'block', marginBottom: '8px', fontWeight: '600' }}>To Phone Number:</label>
        <select
          className="phone-input"
          style={{ width: '100px' }}
          value={countryCode}
          onChange={(e) => setCountryCode(e.target.value)}
        >
          <option value="+1">+1 US</option>
          <option value="+91">+91 IN</option>
        </select>
        <input
          type="tel"
          className="phone-input"
          style={{ flex: 1 }}
          placeholder="9876543210"
          value={phoneNumber}
          onChange={(e) => setPhoneNumber(e.target.value)}
        />
      </div>
      
      <div className={`status ${status === 'Ready' ? '' : status === 'Error' ? 'error' : status === 'Calling...' ? 'calling' : 'active'}`}>
        {status}
      </div>
      <div className="controls">
        <button className="btn btn-primary" onClick={makePhoneCall}>
          Call Number
        </button>
      </div>
      {callId && (
        <div className="call-info">
          <p><strong>Call ID:</strong> {callId}</p>
          <p><strong>From:</strong> {fromCountry.toUpperCase()}</p>
          <p><strong>To:</strong> {calledNumber}</p>
          <button className="btn btn-warning" onClick={terminateCall}>
            Terminate Call
          </button>
        </div>
      )}
    </div>
  );
};

export default PhoneCall;