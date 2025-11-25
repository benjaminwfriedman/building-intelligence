import React, { useState, useEffect } from 'react';
import { DiagramMetadata } from '../types/graph';

interface MetadataFormProps {
  metadata: DiagramMetadata;
  onUpdate: (metadata: DiagramMetadata) => void;
}

export const MetadataForm: React.FC<MetadataFormProps> = ({ metadata, onUpdate }) => {
  const [formData, setFormData] = useState<DiagramMetadata>(metadata);

  useEffect(() => {
    setFormData(metadata);
  }, [metadata]);

  const handleChange = (field: keyof DiagramMetadata, value: string) => {
    const updatedData = { ...formData, [field]: value };
    setFormData(updatedData);
    onUpdate(updatedData);
  };

  const diagramTypes = [
    'plumbing',
    'electrical',
    'hvac',
    'structural',
    'mechanical',
    'fire_safety',
    'other'
  ];

  const floorLevels = [
    'basement',
    'ground',
    'first_floor',
    'second_floor',
    'third_floor',
    'roof',
    'other'
  ];

  return (
    <div className="bg-white rounded-lg shadow p-4 space-y-4">
      <h3 className="text-lg font-semibold text-gray-900">Diagram Information</h3>
      
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Title */}
        <div className="md:col-span-2">
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Title *
          </label>
          <input
            type="text"
            value={formData.title}
            onChange={(e) => handleChange('title', e.target.value)}
            placeholder="Enter diagram title"
            className="w-full border border-gray-300 rounded-md px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            required
          />
        </div>

        {/* Diagram Type */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Diagram Type
          </label>
          <input
            type="text"
            value={formData.diagram_type}
            onChange={(e) => handleChange('diagram_type', e.target.value)}
            placeholder="Enter diagram type..."
            className="w-full border border-gray-300 rounded-md px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            list="diagram-types"
          />
          <datalist id="diagram-types">
            {diagramTypes.map(type => (
              <option key={type} value={type}>
                {type.replace('_', ' ').charAt(0).toUpperCase() + type.replace('_', ' ').slice(1)}
              </option>
            ))}
          </datalist>
          <p className="text-xs text-gray-500 mt-1">
            Common: plumbing, electrical, hvac, structural, mechanical
          </p>
        </div>

        {/* Scale */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Scale
          </label>
          <input
            type="text"
            value={formData.scale}
            onChange={(e) => handleChange('scale', e.target.value)}
            placeholder="e.g., 1:100"
            className="w-full border border-gray-300 rounded-md px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          />
        </div>

        {/* Building Zone */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Building Zone
          </label>
          <input
            type="text"
            value={formData.building_zone}
            onChange={(e) => handleChange('building_zone', e.target.value)}
            placeholder="e.g., kitchen, bathroom"
            className="w-full border border-gray-300 rounded-md px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          />
        </div>

        {/* Floor Level */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Floor Level
          </label>
          <input
            type="text"
            value={formData.floor_level}
            onChange={(e) => handleChange('floor_level', e.target.value)}
            placeholder="Enter floor level..."
            className="w-full border border-gray-300 rounded-md px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            list="floor-levels"
          />
          <datalist id="floor-levels">
            {floorLevels.map(level => (
              <option key={level} value={level}>
                {level.replace('_', ' ').charAt(0).toUpperCase() + level.replace('_', ' ').slice(1)}
              </option>
            ))}
          </datalist>
          <p className="text-xs text-gray-500 mt-1">
            Common: basement, ground, first_floor, second_floor, roof
          </p>
        </div>

        {/* Notes */}
        <div className="md:col-span-2">
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Notes
          </label>
          <textarea
            value={formData.notes}
            onChange={(e) => handleChange('notes', e.target.value)}
            placeholder="Additional notes about this diagram"
            rows={3}
            className="w-full border border-gray-300 rounded-md px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          />
        </div>
      </div>
    </div>
  );
};