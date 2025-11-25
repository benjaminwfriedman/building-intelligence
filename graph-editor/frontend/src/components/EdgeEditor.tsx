import React, { useState, useEffect } from 'react';
import { XMarkIcon, PlusIcon, TrashIcon } from '@heroicons/react/24/outline';
import { GraphEdge, RelationshipType, GraphNode } from '../types/graph';

interface EdgeEditorProps {
  edge: GraphEdge | null;
  isCreating: boolean;
  sourceNode: GraphNode | null;
  targetNode: GraphNode | null;
  availableTypes: { value: string; label: string; }[];
  onSave: (edgeData: Omit<GraphEdge, 'id'> | Partial<GraphEdge>) => void;
  onDelete?: (edgeId: string) => void;
  onCancel: () => void;
}

interface PropertyField {
  key: string;
  value: string;
}

export const EdgeEditor: React.FC<EdgeEditorProps> = ({
  edge,
  isCreating,
  sourceNode,
  targetNode,
  availableTypes,
  onSave,
  onDelete,
  onCancel,
}) => {
  const [formData, setFormData] = useState({
    type: edge?.type || 'CONNECTS_TO',
    source_id: edge?.source_id || sourceNode?.id || '',
    target_id: edge?.target_id || targetNode?.id || '',
  });

  const [properties, setProperties] = useState<PropertyField[]>([]);

  // Initialize properties from edge
  useEffect(() => {
    if (edge?.properties) {
      const propertyFields = Object.entries(edge.properties).map(([key, value]) => ({
        key,
        value: String(value),
      }));
      setProperties(propertyFields);
    } else {
      // Default properties for new edges
      setProperties([
        { key: 'flow_direction', value: '' },
        { key: 'connection_type', value: '' },
      ]);
    }
  }, [edge]);

  // Update form data when nodes change
  useEffect(() => {
    setFormData(prev => ({
      ...prev,
      source_id: edge?.source_id || sourceNode?.id || '',
      target_id: edge?.target_id || targetNode?.id || '',
    }));
  }, [sourceNode, targetNode, edge]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!formData.source_id || !formData.target_id) {
      alert('Both source and target nodes are required');
      return;
    }

    if (formData.source_id === formData.target_id) {
      alert('Source and target nodes must be different');
      return;
    }

    // Convert properties array to object
    const propertiesObj: Record<string, any> = {};
    properties.forEach(prop => {
      if (prop.key.trim() && prop.value.trim()) {
        propertiesObj[prop.key.trim()] = prop.value.trim();
      }
    });

    const edgeData = {
      ...formData,
      properties: propertiesObj,
    };

    onSave(edgeData);
  };

  const addProperty = () => {
    setProperties(prev => [...prev, { key: '', value: '' }]);
  };

  const updateProperty = (index: number, field: 'key' | 'value', value: string) => {
    setProperties(prev => 
      prev.map((prop, i) => 
        i === index ? { ...prop, [field]: value } : prop
      )
    );
  };

  const removeProperty = (index: number) => {
    setProperties(prev => prev.filter((_, i) => i !== index));
  };

  const handleDelete = () => {
    if (edge && onDelete && window.confirm('Are you sure you want to delete this relationship?')) {
      onDelete(edge.id);
    }
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg p-6 w-full max-w-md max-h-[90vh] overflow-y-auto">
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-lg font-semibold">
            {isCreating ? 'Create Relationship' : 'Edit Relationship'}
          </h3>
          <button
            onClick={onCancel}
            className="p-1 hover:bg-gray-100 rounded"
          >
            <XMarkIcon className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Relationship Type */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Relationship Type *
            </label>
            <div className="relative">
              <input
                type="text"
                value={formData.type}
                onChange={(e) => setFormData(prev => ({ ...prev, type: e.target.value }))}
                placeholder="Enter relationship type..."
                className="w-full border border-gray-300 rounded-md px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                list="relationship-types"
                required
              />
              <datalist id="relationship-types">
                {availableTypes.map(type => (
                  <option key={type.value} value={type.value}>
                    {type.label}
                  </option>
                ))}
              </datalist>
            </div>
            <p className="text-xs text-gray-500 mt-1">
              Common types: CONNECTS_TO, FLOWS_TO, ABOVE, BELOW, CONTAINS
            </p>
          </div>

          {/* Source and Target Info */}
          <div className="bg-gray-50 p-3 rounded-md space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-gray-700">From:</span>
              <span className="text-sm text-gray-600">
                {sourceNode?.name || formData.source_id || 'Unknown'}
              </span>
            </div>
            <div className="flex items-center justify-center text-gray-400">
              ↓
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-gray-700">To:</span>
              <span className="text-sm text-gray-600">
                {targetNode?.name || formData.target_id || 'Unknown'}
              </span>
            </div>
          </div>

          {/* Properties */}
          <div>
            <div className="flex justify-between items-center mb-2">
              <label className="block text-sm font-medium text-gray-700">
                Properties
              </label>
              <button
                type="button"
                onClick={addProperty}
                className="flex items-center text-sm text-blue-600 hover:text-blue-800"
              >
                <PlusIcon className="w-4 h-4 mr-1" />
                Add Property
              </button>
            </div>

            {properties.map((property, index) => (
              <div key={index} className="flex gap-2 mb-2">
                <input
                  type="text"
                  placeholder="Property name"
                  value={property.key}
                  onChange={(e) => updateProperty(index, 'key', e.target.value)}
                  className="flex-1 border border-gray-300 rounded-md px-2 py-1 text-sm focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
                <input
                  type="text"
                  placeholder="Value"
                  value={property.value}
                  onChange={(e) => updateProperty(index, 'value', e.target.value)}
                  className="flex-1 border border-gray-300 rounded-md px-2 py-1 text-sm focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
                <button
                  type="button"
                  onClick={() => removeProperty(index)}
                  className="p-1 text-red-600 hover:text-red-800"
                >
                  <TrashIcon className="w-4 h-4" />
                </button>
              </div>
            ))}

            {properties.length === 0 && (
              <p className="text-sm text-gray-500 italic">
                No properties defined. Click "Add Property" to add custom properties.
              </p>
            )}
          </div>

          {/* Path Information */}
          {edge?.path && edge.path.length > 0 && (
            <div className="bg-green-50 p-3 rounded-md">
              <p className="text-xs text-green-700 font-medium mb-1">Custom Path:</p>
              <p className="text-xs text-green-600">
                {edge.path.length} points drawn on diagram
              </p>
            </div>
          )}

          {/* Common Relationship Properties (suggestions) */}
          <div className="bg-blue-50 p-3 rounded-md">
            <p className="text-xs text-blue-700 font-medium mb-1">Common Properties:</p>
            <p className="text-xs text-blue-600">
              flow_direction, connection_type, flow_rate, pressure, distance, angle
            </p>
          </div>

          {/* Action Buttons */}
          <div className="flex gap-2 pt-4">
            <button
              type="submit"
              className="flex-1 bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
            >
              {isCreating ? 'Create Relationship' : 'Update Relationship'}
            </button>

            {!isCreating && onDelete && (
              <button
                type="button"
                onClick={handleDelete}
                className="px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700 focus:ring-2 focus:ring-red-500 focus:ring-offset-2"
              >
                <TrashIcon className="w-4 h-4" />
              </button>
            )}

            <button
              type="button"
              onClick={onCancel}
              className="px-4 py-2 bg-gray-300 text-gray-700 rounded-md hover:bg-gray-400 focus:ring-2 focus:ring-gray-500 focus:ring-offset-2"
            >
              Cancel
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};