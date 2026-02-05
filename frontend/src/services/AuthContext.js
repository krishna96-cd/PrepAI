import React, { createContext, useContext, useState, useEffect } from 'react';
import { authAPI } from './api';

const AuthContext = createContext();

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (token) {
      // Verify token and get user info
      authAPI.getCurrentUser()
        .then(response => {
          if (response.ok) {
            setUser(response.data);
          } else {
            // Token is invalid, clear it
            localStorage.removeItem('token');
            setUser(null);
          }
        })
        .catch(() => {
          // Network error or invalid token
          localStorage.removeItem('token');
          setUser(null);
        })
        .finally(() => {
          setLoading(false);
        });
    } else {
      setLoading(false);
    }
  }, []);

  const login = async (email, password) => {
    try {
      const response = await authAPI.login(email, password);
      if (response.ok) {
        const { access_token } = response.data;
        
        localStorage.setItem('token', access_token);
        
        // Get user info
        const userResponse = await authAPI.getCurrentUser();
        if (userResponse.ok) {
          setUser(userResponse.data);
          return { success: true };
        } else {
          localStorage.removeItem('token');
          return { 
            success: false, 
            error: 'Failed to get user information' 
          };
        }
      } else {
        return { 
          success: false, 
          error: response.data?.detail || 'Login failed' 
        };
      }
    } catch (error) {
      // Handle different error types
      let errorMessage = 'Login failed';
      if (error.response?.data) {
        const data = error.response.data;
        if (typeof data === 'string') {
          errorMessage = data;
        } else if (data.detail) {
          errorMessage = data.detail;
        } else if (Array.isArray(data)) {
          errorMessage = data.map(err => err.msg || err.message || err).join(', ');
        } else if (data.error) {
          errorMessage = data.error;
        }
      }
      return { 
        success: false, 
        error: errorMessage
      };
    }
  };

  const register = async (userData) => {
    try {
      const response = await authAPI.register(userData);
      if (response.ok) {
        return { success: true, data: response.data };
      } else {
        // Handle different error types
        let errorMessage = 'Registration failed';
        if (response.data) {
          const data = response.data;
          if (typeof data === 'string') {
            errorMessage = data;
          } else if (data.detail) {
            errorMessage = data.detail;
          } else if (Array.isArray(data)) {
            errorMessage = data.map(err => err.msg || err.message || err).join(', ');
          } else if (data.error) {
            errorMessage = data.error;
          }
        }
        return { 
          success: false, 
          error: errorMessage
        };
      }
    } catch (error) {
      // Handle different error types
      let errorMessage = 'Registration failed';
      if (error.response?.data) {
        const data = error.response.data;
        if (typeof data === 'string') {
          errorMessage = data;
        } else if (data.detail) {
          errorMessage = data.detail;
        } else if (Array.isArray(data)) {
          errorMessage = data.map(err => err.msg || err.message || err).join(', ');
        } else if (data.error) {
          errorMessage = data.error;
        }
      }
      return { 
        success: false, 
        error: errorMessage
      };
    }
  };

  const logout = () => {
    localStorage.removeItem('token');
    setUser(null);
  };

  const value = {
    user,
    login,
    register,
    logout,
    loading
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}



