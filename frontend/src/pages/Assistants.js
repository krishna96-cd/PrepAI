import React, { useState, useEffect } from 'react';
import { Plus, Settings, Trash2, Edit2, Check, X } from 'lucide-react';
import { assistantAPI } from '../services/api';

const Assistants = () => {
  const [assistants, setAssistants] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [editingAssistant, setEditingAssistant] = useState(null);
  const [loading, setLoading] = useState(false);
  const [formData, setFormData] = useState({
    name: '',
    model_name: 'auto',
    system_prompt: '',
    template: 'Custom',
    // Enhanced Interview Configuration
    interview_type: '',
    difficulty_level: '',
    industry_focus: '',
    interview_style: '',
    specific_skills: [],
    company_type: '',
    // Interview Behavior Settings
    question_style: '',
    feedback_style: '',
    time_per_question: 5,
    max_questions: 10
  });

  // Available AI models
  const availableModels = [
    { id: 'auto', name: 'Auto (Recommended)', description: 'Automatically select the best model' },
    { id: 'gpt-3.5-turbo', name: 'GPT-3.5 Turbo', description: 'Fast and efficient for most tasks' },
    { id: 'gpt-4', name: 'GPT-4', description: 'Most capable model for complex tasks' },
    { id: 'gpt-4-turbo', name: 'GPT-4 Turbo', description: 'Latest GPT-4 with improved performance' },
    { id: 'claude-3-haiku', name: 'Claude 3 Haiku', description: 'Fast and lightweight Claude model' },
    { id: 'claude-3-sonnet', name: 'Claude 3 Sonnet', description: 'Balanced performance and capability' },
    { id: 'claude-3-opus', name: 'Claude 3 Opus', description: 'Most capable Claude model' }
  ];

  useEffect(() => {
    fetchAssistants();
  }, []);

  const fetchAssistants = async () => {
    try {
      const response = await assistantAPI.getAll();
      
      if (response.ok) {
        setAssistants(response.data);
      }
    } catch (error) {
      console.error('Error fetching assistants:', error);
    }
  };

  const handleSubmit = async (e) => {
    debugger
    e.preventDefault();
    setLoading(true);

    try {
      const response = editingAssistant 
        ? await assistantAPI.update(editingAssistant.id, formData)
        : await assistantAPI.create(formData);

      if (response.ok) {
        if (editingAssistant) {
          setAssistants(prev => 
            prev.map(a => a.id === editingAssistant.id ? response.data : a)
          );
        } else {
          setAssistants(prev => [response.data, ...prev]);
        }
        
        resetForm();
      } else {
        alert(`Error: ${response.data.detail || 'Failed to save assistant'}`);
      }
    } catch (error) {
      console.error('Error saving assistant:', error);
      alert('Error saving assistant. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleEdit = (assistant) => {
    setEditingAssistant(assistant);
    setFormData({
      name: assistant.name,
      model_name: assistant.model_name,
      system_prompt: assistant.system_prompt,
      template: assistant.template,
      // Enhanced fields
      interview_type: assistant.interview_type || '',
      difficulty_level: assistant.difficulty_level || '',
      industry_focus: assistant.industry_focus || '',
      interview_style: assistant.interview_style || '',
      specific_skills: assistant.specific_skills || [],
      company_type: assistant.company_type || '',
      question_style: assistant.question_style || '',
      feedback_style: assistant.feedback_style || '',
      time_per_question: assistant.time_per_question || 5,
      max_questions: assistant.max_questions || 10
    });
    setShowForm(true);
  };

  const handleDelete = async (assistantId) => {
    if (window.confirm('Are you sure you want to delete this assistant?')) {
      try {
        const response = await assistantAPI.delete(assistantId);

        if (response.ok) {
          setAssistants(prev => prev.filter(a => a.id !== assistantId));
        } else {
          alert('Error deleting assistant. Please try again.');
        }
      } catch (error) {
        console.error('Error deleting assistant:', error);
        alert('Error deleting assistant. Please try again.');
      }
    }
  };

  const resetForm = () => {
    setFormData({
      name: '',
      model_name: 'auto',
      system_prompt: '',
      template: 'Custom',
      // Enhanced fields
      interview_type: '',
      difficulty_level: '',
      industry_focus: '',
      interview_style: '',
      specific_skills: [],
      company_type: '',
      question_style: '',
      feedback_style: '',
      time_per_question: 5,
      max_questions: 10
    });
    setShowForm(false);
    setEditingAssistant(null);
  };

  const getModelName = (modelId) => {
    const model = availableModels.find(m => m.id === modelId);
    return model ? model.name : modelId;
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">AI Assistants</h1>
          <p className="mt-2 text-gray-600">
            Create and manage your AI interview assistants
          </p>
        </div>
        <button
          onClick={() => setShowForm(true)}
          className="btn-primary flex items-center"
        >
          <Plus className="h-4 w-4 mr-2" />
          Create Assistant
        </button>
      </div>

      {/* Create/Edit Form */}
      {showForm && (
        <div className="card">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-lg font-semibold text-gray-900">
              {editingAssistant ? 'Edit Assistant' : 'Create New Assistant'}
            </h2>
            <button
              onClick={resetForm}
              className="text-gray-400 hover:text-gray-600"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Basic Information */}
            <div>
              <h3 className="text-md font-medium text-gray-900 mb-4">BASICS</h3>
              
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Name *
                  </label>
                  <input
                    type="text"
                    required
                    className="input-field"
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    placeholder="e.g. Interview Coach"
                  />
                  <p className="text-xs text-gray-500 mt-1">
                    Give your meeting assistant a descriptive name to easily identify it for future meetings.
                  </p>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Template
                  </label>
                  <select
                    className="input-field"
                    value={formData.template}
                    onChange={(e) => setFormData({ ...formData, template: e.target.value })}
                  >
                    <option value="Custom">Custom</option>
                    <option value="Interview Coach">Interview Coach</option>
                    <option value="Technical Interviewer">Technical Interviewer</option>
                    <option value="Behavioral Interviewer">Behavioral Interviewer</option>
                  </select>
                  <p className="text-xs text-gray-500 mt-1">
                    Choose a pre-built template optimized for specific meeting types, or select Custom to create your own personalized meeting assistant.
                  </p>
                </div>
              </div>
            </div>

            {/* Configuration */}
            <div>
              <h3 className="text-md font-medium text-gray-900 mb-4">CONFIGURATION</h3>
              
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Model
                  </label>
                  <select
                    className="input-field"
                    value={formData.model_name}
                    onChange={(e) => setFormData({ ...formData, model_name: e.target.value })}
                  >
                    {availableModels.map((model) => (
                      <option key={model.id} value={model.id}>
                        {model.name}
                      </option>
                    ))}
                  </select>
                  <p className="text-xs text-gray-500 mt-1">
                    AI model that will power your meeting assistant's real-time responses.
                  </p>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    System Prompt *
                  </label>
                  <textarea
                    required
                    rows={6}
                    className="input-field"
                    value={formData.system_prompt}
                    onChange={(e) => setFormData({ ...formData, system_prompt: e.target.value })}
                    placeholder="Describe the assistant's behavior, tone, expertise, goals..."
                  />
                  <p className="text-xs text-gray-500 mt-1">
                    Define how your meeting assistant should behave during conversations. Include its role, communication style, expertise areas, and meeting objectives.
                  </p>
                </div>
              </div>

              {/* Enhanced Interview Configuration */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Interview Type
                  </label>
                  <select
                    className="input-field"
                    value={formData.interview_type}
                    onChange={(e) => setFormData({ ...formData, interview_type: e.target.value })}
                  >
                    <option value="">Select interview type...</option>
                    <option value="technical">Technical</option>
                    <option value="behavioral">Behavioral</option>
                    <option value="product">Product Management</option>
                    <option value="system_design">System Design</option>
                    <option value="leadership">Leadership</option>
                    <option value="general">General</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Difficulty Level
                  </label>
                  <select
                    className="input-field"
                    value={formData.difficulty_level}
                    onChange={(e) => setFormData({ ...formData, difficulty_level: e.target.value })}
                  >
                    <option value="">Select difficulty...</option>
                    <option value="junior">Junior (0-2 years)</option>
                    <option value="mid">Mid-level (2-5 years)</option>
                    <option value="senior">Senior (5+ years)</option>
                    <option value="lead">Lead/Staff (7+ years)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Industry Focus
                  </label>
                  <select
                    className="input-field"
                    value={formData.industry_focus}
                    onChange={(e) => setFormData({ ...formData, industry_focus: e.target.value })}
                  >
                    <option value="">Select industry...</option>
                    <option value="tech">Technology</option>
                    <option value="finance">Finance</option>
                    <option value="healthcare">Healthcare</option>
                    <option value="startup">Startup</option>
                    <option value="enterprise">Enterprise</option>
                    <option value="consulting">Consulting</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Interview Style
                  </label>
                  <select
                    className="input-field"
                    value={formData.interview_style}
                    onChange={(e) => setFormData({ ...formData, interview_style: e.target.value })}
                  >
                    <option value="">Select style...</option>
                    <option value="formal">Formal</option>
                    <option value="casual">Casual</option>
                    <option value="technical">Technical</option>
                    <option value="conversational">Conversational</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Company Type
                  </label>
                  <select
                    className="input-field"
                    value={formData.company_type}
                    onChange={(e) => setFormData({ ...formData, company_type: e.target.value })}
                  >
                    <option value="">Select company type...</option>
                    <option value="FAANG">FAANG</option>
                    <option value="startup">Startup</option>
                    <option value="enterprise">Enterprise</option>
                    <option value="consulting">Consulting</option>
                    <option value="fintech">Fintech</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Question Style
                  </label>
                  <select
                    className="input-field"
                    value={formData.question_style}
                    onChange={(e) => setFormData({ ...formData, question_style: e.target.value })}
                  >
                    <option value="">Select style...</option>
                    <option value="direct">Direct</option>
                    <option value="scenario_based">Scenario-based</option>
                    <option value="open_ended">Open-ended</option>
                    <option value="mixed">Mixed</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Feedback Style
                  </label>
                  <select
                    className="input-field"
                    value={formData.feedback_style}
                    onChange={(e) => setFormData({ ...formData, feedback_style: e.target.value })}
                  >
                    <option value="">Select style...</option>
                    <option value="detailed">Detailed</option>
                    <option value="brief">Brief</option>
                    <option value="encouraging">Encouraging</option>
                    <option value="challenging">Challenging</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Time per Question (minutes)
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="30"
                    className="input-field"
                    value={formData.time_per_question}
                    onChange={(e) => setFormData({ ...formData, time_per_question: parseInt(e.target.value) })}
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Max Questions
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="50"
                    className="input-field"
                    value={formData.max_questions}
                    onChange={(e) => setFormData({ ...formData, max_questions: parseInt(e.target.value) })}
                  />
                </div>
              </div>
            </div>

            {/* Action Buttons */}
            <div className="flex justify-end space-x-3 pt-4 border-t border-gray-200">
              <button
                type="button"
                onClick={resetForm}
                className="btn-secondary"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={loading}
                className="btn-primary flex items-center"
              >
                {loading ? (
                  <>
                    <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2"></div>
                    {editingAssistant ? 'Updating...' : 'Creating...'}
                  </>
                ) : (
                  <>
                    <Check className="h-4 w-4 mr-2" />
                    {editingAssistant ? 'Update Assistant' : 'Create Assistant'}
                  </>
                )}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Assistants List */}
      {assistants.length === 0 ? (
        <div className="card text-center py-12">
          <Settings className="h-16 w-16 text-gray-400 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">No assistants yet</h3>
          <p className="text-gray-500 mb-6">
            Create your first AI assistant to get started with personalized interview coaching
          </p>
          <button
            onClick={() => setShowForm(true)}
            className="btn-primary flex items-center mx-auto"
          >
            <Plus className="h-4 w-4 mr-2" />
            Create Your First Assistant
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {assistants.map((assistant) => (
            <div key={assistant.id} className="card">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center space-x-3 mb-2">
                    <h3 className="text-lg font-semibold text-gray-900">{assistant.name}</h3>
                    <span className="px-2 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
                      {getModelName(assistant.model_name)}
                    </span>
                    <span className="px-2 py-1 rounded-full text-xs font-medium bg-gray-100 text-gray-800">
                      {assistant.template}
                    </span>
                  </div>
                  
                  <p className="text-gray-600 mb-3 text-sm">
                    {assistant.system_prompt.length > 150 
                      ? `${assistant.system_prompt.substring(0, 150)}...`
                      : assistant.system_prompt
                    }
                  </p>
                  
                  <div className="text-xs text-gray-500">
                    Created: {new Date(assistant.created_at).toLocaleDateString()}
                  </div>
                </div>

                <div className="flex items-center space-x-2 ml-4">
                  <button
                    onClick={() => handleEdit(assistant)}
                    className="p-2 text-gray-400 hover:text-blue-600"
                    title="Edit Assistant"
                  >
                    <Edit2 className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => handleDelete(assistant.id)}
                    className="p-2 text-gray-400 hover:text-red-600"
                    title="Delete Assistant"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default Assistants;
