import React, { useState, useEffect } from 'react';
import { useDropzone } from 'react-dropzone';
import { resumeAPI } from '../services/api';
import { Upload, FileText, CheckCircle, AlertCircle, Trash2 } from 'lucide-react';

const ResumeUpload = () => {
  const [resumes, setResumes] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchResumes();
  }, []);

  const fetchResumes = async () => {
    try {
      const response = await resumeAPI.getAll();
      // Ensure we always set an array, even if the API returns something else
      setResumes(Array.isArray(response.data) ? response.data : []);
    } catch (error) {
      console.error('Error fetching resumes:', error);
      // Set empty array on error to prevent crashes
      setResumes([]);
    } finally {
      setLoading(false);
    }
  };

  const onDrop = async (acceptedFiles) => {
    const file = acceptedFiles[0];
    if (!file) return;

    setUploading(true);
    try {
      // Create FormData and append the file with the correct field name
      const formData = new FormData();
      formData.append('file', file);
      
      const response = await resumeAPI.upload(formData);
      if (response.ok) {
        // Ensure prev is an array before spreading
        setResumes(prev => {
          const prevArray = Array.isArray(prev) ? prev : [];
          return [response.data.resume, ...prevArray];
        });
      } else {
        alert(`Error: ${response.data?.detail || 'Failed to upload resume'}`);
      }
    } catch (error) {
      console.error('Error uploading resume:', error);
      alert('Error uploading resume. Please try again.');
    } finally {
      setUploading(false);
    }
  };

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
      'text/plain': ['.txt']
    },
    multiple: false
  });

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Resume Analysis</h1>
        <p className="mt-2 text-gray-600">
          Upload your resume to get AI-powered analysis and personalized coaching
        </p>
      </div>

      {/* Upload Area */}
      <div className="card">
        <div
          {...getRootProps()}
          className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
            isDragActive
              ? 'border-primary-500 bg-primary-50'
              : 'border-gray-300 hover:border-primary-400 hover:bg-gray-50'
          } ${uploading ? 'opacity-50 cursor-not-allowed' : ''}`}
        >
          <input {...getInputProps()} disabled={uploading} />
          <Upload className="h-12 w-12 text-gray-400 mx-auto mb-4" />
          {uploading ? (
            <div>
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600 mx-auto mb-4"></div>
              <p className="text-lg font-medium text-gray-900">Analyzing your resume...</p>
              <p className="text-gray-500">This may take a few moments</p>
            </div>
          ) : isDragActive ? (
            <div>
              <p className="text-lg font-medium text-primary-600">Drop your resume here</p>
              <p className="text-gray-500">PDF, DOCX, or TXT files supported</p>
            </div>
          ) : (
            <div>
              <p className="text-lg font-medium text-gray-900">Upload your resume</p>
              <p className="text-gray-500">Drag and drop or click to browse</p>
              <p className="text-sm text-gray-400 mt-2">
                Supports PDF, DOCX, and TXT files
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Resumes List */}
      {Array.isArray(resumes) && resumes.length > 0 && (
        <div className="card">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Your Resumes</h2>
          <div className="space-y-4">
            {Array.isArray(resumes) && resumes.map((resume) => {
              // Skip rendering if resume is null, undefined, or missing required properties
              if (!resume || !resume.id || !resume.filename) {
                return null;
              }
              
              return (
                <div key={resume.id} className="border border-gray-200 rounded-lg p-4">
                  <div className="flex items-start justify-between">
                    <div className="flex items-start space-x-3">
                      <FileText className="h-8 w-8 text-primary-600 mt-1" />
                      <div className="flex-1">
                        <h3 className="font-medium text-gray-900">{resume.filename || 'Unknown File'}</h3>
                        <p className="text-sm text-gray-500 mt-1">
                          Uploaded on {resume.created_at ? new Date(resume.created_at).toLocaleDateString() : 'Unknown Date'}
                        </p>
                      
                      {resume.summary && (
                        <div className="mt-3">
                          <h4 className="text-sm font-medium text-gray-700 mb-2">AI Analysis Summary:</h4>
                          <p className="text-sm text-gray-600 bg-gray-50 p-3 rounded-lg">
                            {resume.summary}
                          </p>
                        </div>
                      )}

                      <div className="mt-3 grid grid-cols-1 md:grid-cols-3 gap-4">
                        {resume.skills && Array.isArray(resume.skills) && resume.skills.length > 0 && (
                          <div>
                            <h4 className="text-sm font-medium text-gray-700 mb-2">Skills ({resume.skills.length})</h4>
                            <div className="flex flex-wrap gap-1">
                              {resume.skills.slice(0, 8).map((skill, index) => (
                                <span
                                  key={index}
                                  className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-primary-100 text-primary-800"
                                >
                                  {skill}
                                </span>
                              ))}
                              {resume.skills.length > 8 && (
                                <span className="text-xs text-gray-500">
                                  +{resume.skills.length - 8} more
                                </span>
                              )}
                            </div>
                          </div>
                        )}

                        {resume.experience_years !== null && resume.experience_years !== undefined && (
                          <div>
                            <h4 className="text-sm font-medium text-gray-700 mb-2">Experience</h4>
                            <p className="text-sm text-gray-600">
                              {resume.experience_years} years
                            </p>
                          </div>
                        )}

                        {resume.education && Array.isArray(resume.education) && resume.education.length > 0 && (
                          <div>
                            <h4 className="text-sm font-medium text-gray-700 mb-2">Education</h4>
                            <div className="space-y-1">
                              {resume.education.slice(0, 2).map((edu, index) => (
                                <p key={index} className="text-sm text-gray-600">
                                  {edu?.degree || 'Unknown Degree'} - {edu?.institution || 'Unknown Institution'}
                                </p>
                              ))}
                              {resume.education.length > 2 && (
                                <p className="text-xs text-gray-500">
                                  +{resume.education.length - 2} more
                                </p>
                              )}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                  
                  <div className="flex items-center space-x-2">
                    <CheckCircle className="h-5 w-5 text-green-500" />
                    <span className="text-sm text-green-600 font-medium">Analyzed</span>
                  </div>
                </div>
              </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Tips */}
      <div className="card bg-blue-50 border-blue-200">
        <h3 className="text-lg font-semibold text-blue-900 mb-3">Tips for Better Analysis</h3>
        <ul className="space-y-2 text-blue-800">
          <li className="flex items-start">
            <CheckCircle className="h-4 w-4 text-blue-600 mt-0.5 mr-2 flex-shrink-0" />
            Use clear, well-formatted resumes with standard sections
          </li>
          <li className="flex items-start">
            <CheckCircle className="h-4 w-4 text-blue-600 mt-0.5 mr-2 flex-shrink-0" />
            Include specific technologies and skills you've used
          </li>
          <li className="flex items-start">
            <CheckCircle className="h-4 w-4 text-blue-600 mt-0.5 mr-2 flex-shrink-0" />
            Mention quantifiable achievements and project outcomes
          </li>
          <li className="flex items-start">
            <CheckCircle className="h-4 w-4 text-blue-600 mt-0.5 mr-2 flex-shrink-0" />
            Keep your resume up-to-date with recent experiences
          </li>
        </ul>
      </div>
    </div>
  );
};

export default ResumeUpload;



