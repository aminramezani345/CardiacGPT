import React, { useState, useEffect } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { ArrowLeft, Heart } from 'lucide-react';
import { authAPI } from '../../services/api';
import './Auth.css';

const Signup = ({ onSignup }) => {
  const navigate = useNavigate();
  const location = useLocation();
  
  const preSelectedRole = location.state?.selectedRole;

  const [formData, setFormData] = useState({
    full_name: '',
    email: '',
    password: '',
    confirm_password: '',
    role: preSelectedRole || 'surgeon'
  });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (preSelectedRole) {
      setFormData(prev => ({ ...prev, role: preSelectedRole }));
    }
  }, [preSelectedRole]);

  const handleChange = (e) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value
    });
    setError('');
  };

  const validateForm = () => {
    if (!formData.full_name.trim()) {
      setError('Full name is required');
      return false;
    }
    if (!formData.email.trim()) {
      setError('Email is required');
      return false;
    }
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(formData.email)) {
      setError('Please enter a valid email address');
      return false;
    }
    if (formData.password.length < 8) {
      setError('Password must be at least 8 characters');
      return false;
    }
    if (formData.password !== formData.confirm_password) {
      setError('Passwords do not match');
      return false;
    }
    return true;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess(false);

    if (!validateForm()) return;

    setLoading(true);

    try {
      const signupData = {
        full_name: formData.full_name,
        email: formData.email,
        password: formData.password,
        role: formData.role
      };

      await authAPI.signup(signupData);
      setSuccess(true);
      
      setTimeout(() => {
        navigate('/login', { 
          state: { 
            message: 'Account created successfully. Please log in.',
            email: formData.email 
          } 
        });
      }, 2000);
      
    } catch (err) {
      setError(err.response?.data?.detail || 'Signup failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const formatRole = (role) => role.charAt(0).toUpperCase() + role.slice(1);

  return (
    <div className="auth-container">
      <div className="auth-card">
        <button className="back-to-landing" onClick={() => navigate('/')}>
          <ArrowLeft size={14} /> Back
        </button>

        <div className="auth-header">
          <Heart size={18} />
          <h1>Cardiac GPT</h1>
        </div>

        <form onSubmit={handleSubmit} className="auth-form">
          <h2>Create account</h2>

          {preSelectedRole && !success && (
            <div className="message message-info">
              Signing up as <strong>{formatRole(preSelectedRole)}</strong>
            </div>
          )}

          {success && (
            <div className="message message-success">
              Account created. Redirecting to login...
            </div>
          )}

          {error && <div className="message message-error">{error}</div>}

          <div className="form-group">
            <label htmlFor="full_name">Full name</label>
            <input
              type="text"
              id="full_name"
              name="full_name"
              value={formData.full_name}
              onChange={handleChange}
              required
              placeholder="Dr. John Smith"
              autoComplete="name"
              disabled={success}
            />
          </div>

          <div className="form-group">
            <label htmlFor="email">Email</label>
            <input
              type="email"
              id="email"
              name="email"
              value={formData.email}
              onChange={handleChange}
              required
              placeholder="doctor@hospital.com"
              autoComplete="email"
              disabled={success}
            />
          </div>

          <div className="form-group">
            <label htmlFor="role">Role</label>
            <select
              id="role"
              name="role"
              value={formData.role}
              onChange={handleChange}
              required
              disabled={success}
            >
              <option value="surgeon">Surgeon</option>
              <option value="anesthesiologist">Anesthesiologist</option>
              <option value="perfusionist">Perfusionist</option>
              <option value="admin">Admin</option>
            </select>
          </div>

          <div className="form-row">
            <div className="form-group">
              <label htmlFor="password">Password</label>
              <input
                type="password"
                id="password"
                name="password"
                value={formData.password}
                onChange={handleChange}
                required
                placeholder="Min 8 characters"
                autoComplete="new-password"
                disabled={success}
              />
            </div>

            <div className="form-group">
              <label htmlFor="confirm_password">Confirm password</label>
              <input
                type="password"
                id="confirm_password"
                name="confirm_password"
                value={formData.confirm_password}
                onChange={handleChange}
                required
                placeholder="Re-enter password"
                autoComplete="new-password"
                disabled={success}
              />
            </div>
          </div>

          <button type="submit" className="auth-button" disabled={loading || success}>
            {loading ? 'Creating account...' : success ? 'Redirecting...' : 'Create account'}
          </button>

          <p className="auth-link">
            Already have an account? <Link to="/login">Log in</Link>
          </p>
        </form>
      </div>
    </div>
  );
};

export default Signup;
