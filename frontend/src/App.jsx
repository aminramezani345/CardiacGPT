// src/App.jsx
import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import LandingPage from './components/Landing/LandingPage';
import Login from './components/Auth/Login';
import Signup from './components/Auth/Signup';
import Dashboard from './components/Dashboard/Dashboard';
import VoiceAssistant from './components/VoiceChat/VoiceAssistant';
import './App.css';

function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [userInfo, setUserInfo] = useState(null);
  const [token, setToken] = useState(null);

  // Check if user is already logged in
  useEffect(() => {
    const savedToken = localStorage.getItem('token');
    const savedUserInfo = localStorage.getItem('userInfo');
    
    console.log('App.jsx - Checking localStorage:', { savedToken, savedUserInfo }); // Debug
    
    if (savedToken && savedUserInfo) {
      try {
        const parsedUserInfo = JSON.parse(savedUserInfo);
        console.log('App.jsx - Parsed user info:', parsedUserInfo); // Debug
        
        setToken(savedToken);
        setUserInfo(parsedUserInfo);
        setIsAuthenticated(true);
      } catch (error) {
        console.error('Error parsing user info:', error);
        // Clear invalid data
        localStorage.removeItem('token');
        localStorage.removeItem('userInfo');
      }
    }
  }, []);

  const handleLogin = (authToken, user) => {
    console.log('App.jsx - handleLogin called with:', { authToken, user }); // Debug
    
    setToken(authToken);
    setUserInfo(user);
    setIsAuthenticated(true);
    
    localStorage.setItem('token', authToken);
    localStorage.setItem('userInfo', JSON.stringify(user));
  };

  const handleSignup = (authToken, user) => {
    console.log('App.jsx - handleSignup called with:', { authToken, user }); // Debug
    
    setToken(authToken);
    setUserInfo(user);
    setIsAuthenticated(true);
    
    localStorage.setItem('token', authToken);
    localStorage.setItem('userInfo', JSON.stringify(user));
  };

  const handleLogout = () => {
    console.log('App.jsx - handleLogout called'); // Debug
    
    setToken(null);
    setUserInfo(null);
    setIsAuthenticated(false);
    
    localStorage.removeItem('token');
    localStorage.removeItem('userInfo');
  };

  return (
    <Router>
      <div className="App">
        <Routes>
          {/* Landing Page */}
          <Route 
            path="/" 
            element={
              isAuthenticated ? 
                <Navigate to="/dashboard" /> : 
                <LandingPage />
            } 
          />
          
          {/* Login Page */}
          <Route 
            path="/login" 
            element={
              !isAuthenticated ? 
                <Login onLogin={handleLogin} /> : 
                <Navigate to="/dashboard" />
            } 
          />
          
          {/* Signup Page */}
          <Route 
            path="/signup" 
            element={
              !isAuthenticated ? 
                <Signup onSignup={handleSignup} /> : 
                <Navigate to="/dashboard" />
            } 
          />
          
          {/* Dashboard */}
          <Route 
            path="/dashboard" 
            element={
              isAuthenticated ? 
                <Dashboard 
                  userInfo={userInfo} 
                  token={token}
                  onLogout={handleLogout}
                /> : 
                <Navigate to="/login" />
            } 
          />
          
          {/* Voice Assistant */}
          <Route 
            path="/voice-assistant" 
            element={
              isAuthenticated ? 
                <VoiceAssistant 
                  userId={userInfo?.email} 
                  userInfo={userInfo}
                /> : 
                <Navigate to="/login" />
            } 
          />
        </Routes>
      </div>
    </Router>
  );
}

export default App;