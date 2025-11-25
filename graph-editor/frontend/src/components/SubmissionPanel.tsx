import React, { useState, useEffect } from 'react';
import { PaperAirplaneIcon, DocumentArrowDownIcon, EyeIcon } from '@heroicons/react/24/outline';
import { User, Building, SubmissionData, GraphData } from '../types/graph';
import { submissionAPI } from '../utils/api';

interface SubmissionPanelProps {
  graphData: GraphData | null;
  imageBase64?: string;
  imageFilename?: string;
  onExport: () => Promise<any>;
  onSubmit: (submissionData: SubmissionData) => Promise<void>;
}

export const SubmissionPanel: React.FC<SubmissionPanelProps> = ({
  graphData,
  imageBase64,
  imageFilename,
  onExport,
  onSubmit,
}) => {
  const [users, setUsers] = useState<User[]>([]);
  const [buildings, setBuildings] = useState<Building[]>([]);
  const [selectedUserId, setSelectedUserId] = useState<number | null>(null);
  const [selectedBuildingId, setSelectedBuildingId] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showPreview, setShowPreview] = useState(false);
  const [exportData, setExportData] = useState<any>(null);

  // Load users and buildings
  useEffect(() => {
    const loadData = async () => {
      try {
        const result = await submissionAPI.getUsersAndBuildings();
        if (result.success) {
          setUsers(result.data.users || []);
          setBuildings(result.data.buildings || []);
          
          // Auto-select first options if available
          if (result.data.users?.length > 0) {
            setSelectedUserId(result.data.users[0].id);
          }
          if (result.data.buildings?.length > 0) {
            setSelectedBuildingId(result.data.buildings[0].id);
          }
        }
      } catch (err) {
        console.error('Failed to load users and buildings:', err);
      }
    };
    
    loadData();
  }, []);

  const handleExport = async () => {
    try {
      const data = await onExport();
      setExportData(data);
      
      // Download JSON file
      const blob = new Blob([JSON.stringify(data, null, 2)], { 
        type: 'application/json' 
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${data.title || 'diagram'}_${data.diagram_id}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError('Failed to export diagram');
    }
  };

  const handlePreview = async () => {
    try {
      const data = await onExport();
      setExportData(data);
      setShowPreview(true);
    } catch (err) {
      setError('Failed to generate preview');
    }
  };

  const handleSubmit = async () => {
    if (!selectedUserId || !selectedBuildingId || !graphData) {
      setError('Please select both user and building');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const submissionData: SubmissionData = {
        user_id: selectedUserId,
        building_id: selectedBuildingId,
        graph_data: graphData,
        image_base64: imageBase64,
        image_filename: imageFilename,
      };

      await onSubmit(submissionData);
    } catch (err: any) {
      setError(err.message || 'Submission failed');
    } finally {
      setLoading(false);
    }
  };

  const hasValidData = graphData && graphData.nodes.length > 0 && graphData.metadata.title.trim();

  return (
    <div className="bg-white rounded-lg shadow p-4 space-y-4">
      <h3 className="text-lg font-semibold text-gray-900">Export & Submit</h3>

      {/* Statistics */}
      {graphData && (
        <div className="grid grid-cols-3 gap-4 p-3 bg-gray-50 rounded-md">
          <div className="text-center">
            <div className="text-2xl font-bold text-blue-600">{graphData.nodes.length}</div>
            <div className="text-sm text-gray-600">Nodes</div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold text-green-600">{graphData.edges.length}</div>
            <div className="text-sm text-gray-600">Edges</div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold text-purple-600">
              {imageBase64 ? '✓' : '✗'}
            </div>
            <div className="text-sm text-gray-600">Image</div>
          </div>
        </div>
      )}

      {/* Export Section */}
      <div className="space-y-2">
        <h4 className="font-medium text-gray-900">Export Options</h4>
        <div className="flex gap-2">
          <button
            onClick={handlePreview}
            disabled={!hasValidData}
            className="flex items-center px-3 py-2 bg-gray-600 text-white rounded-md hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <EyeIcon className="w-4 h-4 mr-1" />
            Preview JSON
          </button>
          
          <button
            onClick={handleExport}
            disabled={!hasValidData}
            className="flex items-center px-3 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <DocumentArrowDownIcon className="w-4 h-4 mr-1" />
            Download JSON
          </button>
        </div>
      </div>

      {/* Submission Section */}
      <div className="space-y-3 border-t pt-4">
        <h4 className="font-medium text-gray-900">Submit to System</h4>
        
        {/* User Selection */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            User
          </label>
          <select
            value={selectedUserId || ''}
            onChange={(e) => setSelectedUserId(Number(e.target.value))}
            className="w-full border border-gray-300 rounded-md px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          >
            <option value="">Select user...</option>
            {users.map(user => (
              <option key={user.id} value={user.id}>
                {user.username} ({user.email})
              </option>
            ))}
          </select>
        </div>

        {/* Building Selection */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Building
          </label>
          <select
            value={selectedBuildingId || ''}
            onChange={(e) => setSelectedBuildingId(Number(e.target.value))}
            className="w-full border border-gray-300 rounded-md px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          >
            <option value="">Select building...</option>
            {buildings.map(building => (
              <option key={building.id} value={building.id}>
                {building.name} - {building.address}
              </option>
            ))}
          </select>
        </div>

        {/* Submit Button */}
        <button
          onClick={handleSubmit}
          disabled={!hasValidData || !selectedUserId || !selectedBuildingId || loading}
          className="w-full flex items-center justify-center px-4 py-3 bg-green-600 text-white rounded-md hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed font-medium"
        >
          {loading ? (
            <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2" />
          ) : (
            <PaperAirplaneIcon className="w-4 h-4 mr-2" />
          )}
          {loading ? 'Submitting...' : 'Submit to System'}
        </button>
      </div>

      {/* Error Display */}
      {error && (
        <div className="p-3 bg-red-50 border border-red-200 rounded-md">
          <p className="text-sm text-red-700">{error}</p>
        </div>
      )}

      {/* Validation Messages */}
      {!hasValidData && (
        <div className="p-3 bg-yellow-50 border border-yellow-200 rounded-md">
          <p className="text-sm text-yellow-700">
            To export or submit, ensure you have:
          </p>
          <ul className="text-sm text-yellow-700 mt-1 ml-4 list-disc">
            {!graphData?.metadata.title.trim() && <li>A diagram title</li>}
            {!graphData?.nodes.length && <li>At least one node</li>}
          </ul>
        </div>
      )}

      {/* Preview Modal */}
      {showPreview && exportData && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-2xl max-h-[80vh] overflow-y-auto">
            <div className="flex justify-between items-center mb-4">
              <h3 className="text-lg font-semibold">JSON Preview</h3>
              <button
                onClick={() => setShowPreview(false)}
                className="text-gray-500 hover:text-gray-700"
              >
                ✕
              </button>
            </div>
            <pre className="text-xs bg-gray-100 p-4 rounded overflow-auto">
              {JSON.stringify(exportData, null, 2)}
            </pre>
            <div className="mt-4 flex gap-2">
              <button
                onClick={handleExport}
                className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
              >
                Download
              </button>
              <button
                onClick={() => setShowPreview(false)}
                className="px-4 py-2 bg-gray-300 text-gray-700 rounded hover:bg-gray-400"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};