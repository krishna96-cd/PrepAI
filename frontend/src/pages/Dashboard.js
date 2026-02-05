import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../services/AuthContext';
import { resumeAPI, projectsAPI, assistantAPI } from '../services/api';
import { 
  FileText, 
  Briefcase, 
  MessageSquare, 
  Upload, 
  Plus,
  TrendingUp,
  Award,
  Clock,
  Bot,
  Play,
  ChevronDown
} from 'lucide-react';

const Dashboard = () => {
  const { user } = useAuth();
  const [resumes, setResumes] = useState([]);
  const [projects, setProjects] = useState([]);
  const [assistants, setAssistants] = useState([]);
  const [selectedAssistant, setSelectedAssistant] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [resumesResponse, projectsResponse, assistantsResponse] = await Promise.all([
          resumeAPI.getAll(),
          projectsAPI.getAll(),
          assistantAPI.getAll()
        ]);
        
        // Ensure we always set arrays, even if the API returns something else
        setResumes(Array.isArray(resumesResponse.data) ? resumesResponse.data : []);
        setProjects(Array.isArray(projectsResponse.data) ? projectsResponse.data : []);
        setAssistants(Array.isArray(assistantsResponse.data) ? assistantsResponse.data : []);
      } catch (error) {
        console.error('Error fetching data:', error);
        // Set empty arrays on error to prevent crashes
        setResumes([]);
        setProjects([]);
        setAssistants([]);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, []);

  const getTotalSkills = () => {
    const allSkills = new Set();
    
    // Ensure resumes is an array before iterating
    if (Array.isArray(resumes)) {
      resumes.forEach(resume => {
        if (resume.skills) {
          resume.skills.forEach(skill => allSkills.add(skill));
        }
      });
    }
    
    // Ensure projects is an array before iterating
    if (Array.isArray(projects)) {
      projects.forEach(project => {
        if (project.skills_demonstrated) {
          project.skills_demonstrated.forEach(skill => allSkills.add(skill));
        }
      });
    }
    
    return allSkills.size;
  };

  const getTotalExperience = () => {
    // Ensure resumes is an array before using reduce
    if (!Array.isArray(resumes)) {
      return 0;
    }
    return resumes.reduce((total, resume) => total + (resume.experience_years || 0), 0);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Welcome Section */}
      <div className="bg-gradient-to-r from-primary-600 to-primary-700 rounded-lg p-6 text-white">
        <h1 className="text-2xl font-bold">
          Welcome back, {user?.full_name || user?.username}!
        </h1>
        <p className="mt-2 text-primary-100">
          Ready to ace your next interview? Let's prepare together.
        </p>
      </div>

      {/* AI Assistant Selection */}
      {Array.isArray(assistants) && assistants.length > 0 && (
        <div className="card bg-gradient-to-r from-blue-50 to-indigo-50 border-blue-200">
          <div className="flex items-center justify-between">
            <div className="flex-1">
              <h3 className="text-lg font-semibold text-gray-900 mb-2">AI Interview Assistant</h3>
              <p className="text-gray-600 mb-4">
                Select an AI assistant to help you practice interviews with real-time feedback
              </p>
              
              <div className="flex items-center space-x-4">
                <div className="flex-1">
                  <label htmlFor="assistant-select" className="block text-sm font-medium text-gray-700 mb-2">
                    Choose Assistant
                  </label>
                  <div className="relative">
                    <select
                      id="assistant-select"
                      value={selectedAssistant?.id || ''}
                      onChange={(e) => {
                        const assistant = assistants.find(a => a.id === parseInt(e.target.value));
                        setSelectedAssistant(assistant);
                      }}
                      className="w-full pl-10 pr-10 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 bg-white"
                    >
                      <option value="">Select an assistant...</option>
                      {assistants.map((assistant) => (
                        <option key={assistant.id} value={assistant.id}>
                          {assistant.name}
                        </option>
                      ))}
                    </select>
                    <Bot className="absolute left-3 top-2.5 h-5 w-5 text-gray-400" />
                    <ChevronDown className="absolute right-3 top-2.5 h-5 w-5 text-gray-400" />
                  </div>
                </div>
                
                <div className="flex-shrink-0">
                  <button
                    onClick={() => {
                      if (selectedAssistant) {
                        // Navigate to interview session
                        window.location.href = `/interview/${selectedAssistant.id}`;
                      }
                    }}
                    disabled={!selectedAssistant}
                    className="btn-primary flex items-center space-x-2 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <Play className="h-4 w-4" />
                    <span>Launch Assistant</span>
                  </button>
                </div>
              </div>
              
              {selectedAssistant && (
                <div className="mt-4 p-3 bg-white rounded-lg border border-blue-200">
                  <h4 className="font-medium text-gray-900">{selectedAssistant.name}</h4>
                  <p className="text-sm text-gray-600 mt-1">
                    {selectedAssistant.description || 'AI-powered interview assistant ready to help you practice.'}
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Stats Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <div className="card">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <FileText className="h-8 w-8 text-primary-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Resumes</p>
              <p className="text-2xl font-semibold text-gray-900">{Array.isArray(resumes) ? resumes.length : 0}</p>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <Briefcase className="h-8 w-8 text-green-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Projects</p>
              <p className="text-2xl font-semibold text-gray-900">{Array.isArray(projects) ? projects.length : 0}</p>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <Award className="h-8 w-8 text-yellow-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Skills</p>
              <p className="text-2xl font-semibold text-gray-900">{getTotalSkills()}</p>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <Clock className="h-8 w-8 text-blue-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Experience</p>
              <p className="text-2xl font-semibold text-gray-900">{getTotalExperience()} years</p>
            </div>
          </div>
        </div>
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Resume Section */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">Resume Analysis</h2>
            <Link
              to="/resume"
              className="btn-primary flex items-center"
            >
              <Upload className="h-4 w-4 mr-2" />
              Upload Resume
            </Link>
          </div>
          
          {!Array.isArray(resumes) || resumes.length === 0 ? (
            <div className="text-center py-8">
              <FileText className="h-12 w-12 text-gray-400 mx-auto mb-4" />
              <p className="text-gray-500 mb-4">No resumes uploaded yet</p>
              <p className="text-sm text-gray-400">
                Upload your resume to get AI-powered analysis and personalized coaching
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {Array.isArray(resumes) && resumes.slice(0, 2).map((resume) => (
                <div key={resume.id} className="border border-gray-200 rounded-lg p-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="font-medium text-gray-900">{resume.filename}</p>
                      <p className="text-sm text-gray-500">
                        {resume.skills?.length || 0} skills • {resume.experience_years || 0} years experience
                      </p>
                    </div>
                    <span className="text-xs text-gray-400">
                      {new Date(resume.created_at).toLocaleDateString()}
                    </span>
                  </div>
                </div>
              ))}
              {Array.isArray(resumes) && resumes.length > 2 && (
                <p className="text-sm text-gray-500 text-center">
                  +{resumes.length - 2} more resumes
                </p>
              )}
            </div>
          )}
        </div>

        {/* Projects Section */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">Project Experience</h2>
            <Link
              to="/projects"
              className="btn-primary flex items-center"
            >
              <Plus className="h-4 w-4 mr-2" />
              Add Project
            </Link>
          </div>
          
          {!Array.isArray(projects) || projects.length === 0 ? (
            <div className="text-center py-8">
              <Briefcase className="h-12 w-12 text-gray-400 mx-auto mb-4" />
              <p className="text-gray-500 mb-4">No projects added yet</p>
              <p className="text-sm text-gray-400">
                Add your project experiences for better personalized coaching
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {Array.isArray(projects) && projects.slice(0, 2).map((project) => (
                <div key={project.id} className="border border-gray-200 rounded-lg p-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="font-medium text-gray-900">{project.title}</p>
                      <p className="text-sm text-gray-500">
                        {project.company} • Complexity: {project.complexity_score}/10
                      </p>
                    </div>
                    <span className="text-xs text-gray-400">
                      {new Date(project.created_at).toLocaleDateString()}
                    </span>
                  </div>
                </div>
              ))}
              {Array.isArray(projects) && projects.length > 2 && (
                <p className="text-sm text-gray-500 text-center">
                  +{projects.length - 2} more projects
                </p>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Interview Chat CTA */}
      <div className="card bg-gradient-to-r from-green-50 to-blue-50 border-green-200">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-lg font-semibold text-gray-900">Ready for Interview Practice?</h3>
            <p className="text-gray-600 mt-1">
              Start practicing with our AI-powered interview coach
            </p>
          </div>
          <Link
            to="/chat"
            className="btn-primary flex items-center bg-green-600 hover:bg-green-700"
          >
            <MessageSquare className="h-4 w-4 mr-2" />
            Start Chat
          </Link>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;



