import React, { useState, useEffect } from 'react';
import { XMarkIcon, PlusIcon, TrashIcon } from '@heroicons/react/24/outline';
import { GraphNode, ComponentType } from '../types/graph';

interface NodeEditorProps {
  node: GraphNode | null;
  isCreating: boolean;
  availableTypes: { value: string; label: string; }[];
  onSave: (nodeData: Omit<GraphNode, 'id'> | Partial<GraphNode>) => void;
  onDelete?: (nodeId: string) => void;
  onCancel: () => void;
}

interface PropertyField {
  key: string;
  value: string;
}

export const NodeEditor: React.FC<NodeEditorProps> = ({
  node,
  isCreating,
  availableTypes,
  onSave,
  onDelete,
  onCancel,
}) => {
  const [formData, setFormData] = useState({
    type: node?.type || 'pipe',
    name: node?.name || '',
  });

  const [properties, setProperties] = useState<PropertyField[]>([]);

  // Initialize properties from node
  useEffect(() => {
    if (node?.properties) {
      const propertyFields = Object.entries(node.properties).map(([key, value]) => ({
        key,
        value: String(value),
      }));
      setProperties(propertyFields);
    } else {
      // Default properties for new nodes
      setProperties([
        { key: 'material', value: '' },
        { key: 'size', value: '' },
      ]);
    }
  }, [node]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!formData.name.trim()) {
      alert('Node name is required');
      return;
    }

    // Convert properties array to object
    const propertiesObj: Record<string, any> = {};
    properties.forEach(prop => {
      if (prop.key.trim() && prop.value.trim()) {
        propertiesObj[prop.key.trim()] = prop.value.trim();
      }
    });

    const nodeData = {
      ...formData,
      properties: propertiesObj,
      ...(node && {
        position: node.position,
        dimensions: node.dimensions,
      }),
    };

    onSave(nodeData);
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
    if (node && onDelete && window.confirm('Are you sure you want to delete this node?')) {
      onDelete(node.id);
    }
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg p-6 w-full max-w-md max-h-[90vh] overflow-y-auto">
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-lg font-semibold">
            {isCreating ? 'Create Node' : 'Edit Node'}
          </h3>
          <button
            onClick={onCancel}
            className="p-1 hover:bg-gray-100 rounded"
          >
            <XMarkIcon className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Component Type */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Component Type *
            </label>
            <div className="relative">
              <input
                type="text"
                value={formData.type}
                onChange={(e) => setFormData(prev => ({ ...prev, type: e.target.value }))}
                placeholder="Enter component type..."
                className="w-full border border-gray-300 rounded-md px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                list="component-types"
                required
              />
              <datalist id="component-types">
                {availableTypes.map(type => (
                  <option key={type.value} value={type.value}>
                    {type.label}
                  </option>
                ))}
              </datalist>
            </div>
            <p className="text-xs text-gray-500 mt-1">
              Common types: pipe, valve, fixture, fitting, connector, vent
            </p>
          </div>

          {/* Node Name */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Name *
            </label>
            <input
              type="text"
              value={formData.name}
              onChange={(e) => setFormData(prev => ({ ...prev, name: e.target.value }))}
              placeholder="Enter component name"
              className="w-full border border-gray-300 rounded-md px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              required
            />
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

          {/* Position Info (for existing nodes) */}
          {node && (
            <div className="bg-gray-50 p-3 rounded-md">
              <p className="text-sm text-gray-600">
                Position: ({Math.round(node.position.x)}, {Math.round(node.position.y)})
              </p>
            </div>
          )}

          {/* Action Buttons */}
          <div className="flex gap-2 pt-4">
            <button
              type="submit"
              className="flex-1 bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
            >
              {isCreating ? 'Create Node' : 'Update Node'}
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