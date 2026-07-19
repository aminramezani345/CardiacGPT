import React, { useState } from 'react';
import { FileText, FlaskConical, Image, FolderOpen, Upload, Check, X, Loader2 } from 'lucide-react';
import { uploadAPI } from '../../services/api';
import './DataEntry.css';

const FileUpload = ({ token, userType, patientId }) => {
  const [selectedFiles, setSelectedFiles] = useState({
    medical_report: null,
    lab_results: null,
    imaging: null,
    other: null
  });
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState({});
  const [message, setMessage] = useState({ type: '', text: '' });

  const fileTypes = [
    {
      key: 'medical_report',
      label: 'Medical Reports',
      icon: <FileText size={18} />,
      accept: '.pdf,.doc,.docx',
      description: 'Patient medical history, previous surgeries, etc.'
    },
    {
      key: 'lab_results',
      label: 'Lab Results',
      icon: <FlaskConical size={18} />,
      accept: '.pdf,.xlsx,.csv',
      description: 'Blood tests, urinalysis, etc.'
    },
    {
      key: 'imaging',
      label: 'Imaging Studies',
      icon: <Image size={18} />,
      accept: '.pdf,.jpg,.png,.dcm',
      description: 'X-rays, CT scans, MRI, DICOM files'
    },
    {
      key: 'other',
      label: 'Other Documents',
      icon: <FolderOpen size={18} />,
      accept: '*',
      description: 'Any other relevant medical documents'
    }
  ];

  const handleFileSelect = (fileType, event) => {
    const file = event.target.files[0];
    if (file) {
      setSelectedFiles(prev => ({ ...prev, [fileType]: file }));
      setMessage({ type: '', text: '' });
    }
  };

  const handleRemoveFile = (fileType) => {
    setSelectedFiles(prev => ({ ...prev, [fileType]: null }));
    setUploadStatus(prev => {
      const newStatus = { ...prev };
      delete newStatus[fileType];
      return newStatus;
    });
  };

  const handleUploadSingle = async (fileType) => {
    const file = selectedFiles[fileType];
    if (!file) return;

    setUploading(true);
    setUploadStatus(prev => ({ ...prev, [fileType]: 'uploading' }));

    try {
      await uploadAPI.uploadFile(file, fileType, patientId);
      setUploadStatus(prev => ({ ...prev, [fileType]: 'success' }));
      setMessage({ type: 'success', text: `${file.name} uploaded successfully.` });

      setTimeout(() => handleRemoveFile(fileType), 2000);
    } catch (error) {
      setUploadStatus(prev => ({ ...prev, [fileType]: 'error' }));
      setMessage({ type: 'error', text: error.response?.data?.detail || 'Upload failed' });
    } finally {
      setUploading(false);
    }
  };

  const handleUploadAll = async () => {
    const filesToUpload = Object.entries(selectedFiles).filter(([_, file]) => file !== null);
    if (filesToUpload.length === 0) {
      setMessage({ type: 'error', text: 'Please select at least one file.' });
      return;
    }

    setUploading(true);
    setMessage({ type: '', text: '' });

    for (const [fileType, file] of filesToUpload) {
      setUploadStatus(prev => ({ ...prev, [fileType]: 'uploading' }));
      try {
        await uploadAPI.uploadFile(file, fileType, patientId);
        setUploadStatus(prev => ({ ...prev, [fileType]: 'success' }));
      } catch (error) {
        setUploadStatus(prev => ({ ...prev, [fileType]: 'error' }));
      }
    }

    setUploading(false);
    setMessage({ type: 'success', text: `Uploaded ${filesToUpload.length} file(s).` });

    setTimeout(() => {
      setSelectedFiles({ medical_report: null, lab_results: null, imaging: null, other: null });
      setUploadStatus({});
    }, 2000);
  };

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
  };

  const StatusIcon = ({ status }) => {
    if (status === 'uploading') return <Loader2 size={14} className="spin-icon" />;
    if (status === 'success') return <Check size={14} />;
    if (status === 'error') return <X size={14} />;
    return null;
  };

  return (
    <div className="file-upload-container">
      <div className="upload-header">
        <h3>Upload Medical Files</h3>
        <p>Upload patient documents, reports, and imaging studies</p>
      </div>

      {message.text && (
        <div className={`upload-message ${message.type}`}>
          {message.text}
        </div>
      )}

      <div className="upload-grid">
        {fileTypes.map(ft => (
          <div key={ft.key} className="upload-card">
            <div className="upload-card-header">
              <span className="upload-icon">{ft.icon}</span>
              <div>
                <h4>{ft.label}</h4>
                <p className="upload-description">{ft.description}</p>
              </div>
            </div>

            {!selectedFiles[ft.key] ? (
              <label className="file-input-label">
                <input
                  type="file"
                  accept={ft.accept}
                  onChange={(e) => handleFileSelect(ft.key, e)}
                  style={{ display: 'none' }}
                />
                <div className="file-drop-zone">
                  <Upload size={16} />
                  <span>Select file</span>
                </div>
              </label>
            ) : (
              <div className="selected-file">
                <div className="file-info">
                  <span className="file-name">{selectedFiles[ft.key].name}</span>
                  <span className="file-size">{formatFileSize(selectedFiles[ft.key].size)}</span>
                </div>

                {uploadStatus[ft.key] && (
                  <span className={`upload-status status-${uploadStatus[ft.key]}`}>
                    <StatusIcon status={uploadStatus[ft.key]} />
                    {uploadStatus[ft.key] === 'uploading' ? 'Uploading' : uploadStatus[ft.key] === 'success' ? 'Done' : 'Failed'}
                  </span>
                )}

                <div className="file-actions">
                  <button
                    onClick={() => handleUploadSingle(ft.key)}
                    disabled={uploading || uploadStatus[ft.key] === 'success'}
                    className="btn-upload-single"
                  >
                    {uploadStatus[ft.key] === 'success' ? 'Uploaded' : 'Upload'}
                  </button>
                  <button
                    onClick={() => handleRemoveFile(ft.key)}
                    disabled={uploading}
                    className="btn-remove"
                  >
                    Remove
                  </button>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>

      <div className="upload-actions">
        <button
          onClick={handleUploadAll}
          disabled={uploading || Object.values(selectedFiles).every(f => f === null)}
          className="btn-upload-all"
        >
          {uploading ? 'Uploading...' : 'Upload All Files'}
        </button>
      </div>

      <div className="upload-info">
        <h4>Supported file types</h4>
        <ul>
          <li><strong>Medical Reports:</strong> PDF, DOC, DOCX</li>
          <li><strong>Lab Results:</strong> PDF, Excel (XLSX), CSV</li>
          <li><strong>Imaging:</strong> PDF, JPG, PNG, DICOM</li>
          <li><strong>Other:</strong> All file types accepted</li>
        </ul>
      </div>
    </div>
  );
};

export default FileUpload;
